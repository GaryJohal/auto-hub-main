import os
import sys
import inspect
import importlib
import psycopg2
from typing import Dict, Any

# Ensure app is in path so we can import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def _get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "agent_rbac"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", "password")
    )

def _parse_type(t: Any) -> str:
    """Basic mapper from Python type annotations to JSON Schema types."""
    if t == int: return "integer"
    if t == float: return "number"
    if t == bool: return "boolean"
    if t == list or t == tuple: return "array"
    if t == dict: return "object"
    return "string"

def _generate_json_schema(func) -> Dict[str, Any]:
    """Uses the inspect module to build a JSON Schema for a function's parameters."""
    sig = inspect.signature(func)
    schema = {
        "type": "object",
        "properties": {},
        "required": []
    }
    
    for param_name, param in sig.parameters.items():
        if param_name in ('self', 'cls'):
            continue
            
        param_schema = {}
        
        # Handle Type Hints
        if param.annotation != inspect.Parameter.empty:
            # Handle Optional[...] / Union types naively by stringifying
            ann_str = str(param.annotation)
            if 'int' in ann_str.lower():
                param_schema['type'] = 'integer'
            elif 'float' in ann_str.lower():
                param_schema['type'] = 'number'
            elif 'bool' in ann_str.lower():
                param_schema['type'] = 'boolean'
            elif 'list' in ann_str.lower() or 'sequence' in ann_str.lower():
                param_schema['type'] = 'array'
            elif 'dict' in ann_str.lower() or 'mapping' in ann_str.lower():
                param_schema['type'] = 'object'
            else:
                param_schema['type'] = 'string'
        else:
            param_schema['type'] = 'string' # default
            
        # Handle Defaults
        if param.default != inspect.Parameter.empty:
            param_schema['default'] = param.default
        else:
            schema['required'].append(param_name)
            
        schema['properties'][param_name] = param_schema
        
    return schema

def register_integration_tools():
    """Scrapes all tools.py across integration folders and syncs to the database."""
    # Handle Docker vs Local paths
    if os.path.exists('/app/app/integrations'):
        base_dir = '/app/app/integrations'
    else:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../app/integrations'))
    
    print("Starting integration tools registration...")
    
    conn = _get_db_connection()
    try:
        active_tool_ids = []
        with conn.cursor() as cur:
            for item in os.listdir(base_dir):
                integration_path = os.path.join(base_dir, item)
                
                if os.path.isdir(integration_path):
                    tools_file = os.path.join(integration_path, 'tools.py')
                    
                    if os.path.exists(tools_file):
                        slug = item.lower()
                        print(f"\nProcessing integration '{slug}'...")
                        
                        # 1. Look up the source ID by joining with integration_definitions
                        lookup_query = """
                        SELECT s.id 
                        FROM agent_client_analyzer.integration_sources s
                        JOIN agent_client_analyzer.integration_definitions d ON s.integration_definition_id = d.id
                        WHERE d.name = %s OR REPLACE(d.name, '-', '') = %s;
                        """
                        cur.execute(lookup_query, (slug, slug))
                        source_row = cur.fetchone()
                        
                        if not source_row:
                            print(f"  WARNING: No integration_source found with slug/name '{slug}'. Skipping.")
                            continue
                            
                        source_id = source_row[0]
                        
                        # 2. Dynamically import the tools module
                        module_name = f"app.integrations.{slug}.tools"
                        try:
                            module = importlib.import_module(module_name)
                        except Exception as e:
                            print(f"  ERROR: Failed to import {module_name}: {e}")
                            continue
                        
                        # 3. Process each function
                        functions = inspect.getmembers(module, inspect.isfunction)
                        found_count = 0
                        
                        for func_name, func in functions:
                            # Skip private/internal functions
                            if func_name.startswith('_'):
                                continue
                            
                            # Ensure the function was actually defined in THIS module, not imported
                            if inspect.getmodule(func).__name__ != module_name:
                                continue
                                
                            docstring = inspect.getdoc(func) or f"{func_name} action."
                            
                            # Generate an aesthetic display name (e.g. get_tickets -> Get Tickets)
                            display_name = func_name.replace('_', ' ').title()
                            
                            # Generate Parameter Schema
                            schema = _generate_json_schema(func)
                            
                            import json
                            schema_json = json.dumps(schema)
                            
                            # 4. Upsert into database
                            upsert_query = """
                            INSERT INTO agent_client_analyzer.integration_tools 
                            (integration_source_id, function_name, display_name, description, params_schema, is_active)
                            VALUES (%s, %s, %s, %s, %s, TRUE)
                            ON CONFLICT (integration_source_id, function_name) 
                            DO UPDATE SET
                                display_name = EXCLUDED.display_name,
                                description = EXCLUDED.description,
                                params_schema = EXCLUDED.params_schema,
                                is_active = TRUE,
                                updated_at = NOW()
                            RETURNING id;
                            """
                            cur.execute(upsert_query, (source_id, func_name, display_name, docstring, schema_json))
                            synced_tool_id = cur.fetchone()[0]
                            active_tool_ids.append(synced_tool_id)
                            
                            found_count += 1
                            print(f"  - Synced [{func_name}]")
                            
                        print(f"  Finished {slug}. {found_count} tools registered.")
                        
            # Deactivate tools that were NOT found during this scan
            if active_tool_ids:
                # 1. Update tools to inactive
                cur.execute("""
                    UPDATE agent_client_analyzer.integration_tools
                    SET is_active = FALSE, updated_at = NOW()
                    WHERE id != ALL(%s::uuid[]) AND is_active = TRUE
                    RETURNING id, function_name;
                """, (active_tool_ids,))
                
                deactivated_tools = cur.fetchall()
                if deactivated_tools:
                    print(f"\nDeactivated {len(deactivated_tools)} orphaned tools:")
                    for t in deactivated_tools:
                        print(f"  - Removed [{t[1]}]")
                        
                    # 2. Extract IDs for cascade
                    deact_ids = [t[0] for t in deactivated_tools]
                    
                    # 3. Wipe tool configs that were relying on those deactivated tools
                    cur.execute("""
                        DELETE FROM agent_client_analyzer.client_metric_tool_configs
                        WHERE integration_tool_id = ANY(%s)
                        RETURNING client_metric_id;
                    """, (deact_ids,))
                    wiped_configs = cur.fetchall()
                    
                    if wiped_configs:
                        print(f"  - Deleted {len(wiped_configs)} client metric tool bindings.")
                        
                        # 4. Wipe the parent client_metrics if they no longer have ANY underlying tool configs 
                        #    (because a metric without a tool config is broken in this v2 design)
                        cur.execute("""
                            DELETE FROM agent_client_analyzer.client_metrics cm
                            WHERE NOT EXISTS (
                                SELECT 1 FROM agent_client_analyzer.client_metric_tool_configs cmtc
                                WHERE cmtc.client_metric_id = cm.id
                            );
                        """)
                        orphaned_metrics_deleted = cur.rowcount
                        if orphaned_metrics_deleted > 0:
                            print(f"  - Deleted {orphaned_metrics_deleted} orphaned client_metrics that lost their tool configs.")
            
            conn.commit()
            print("\nRegistration complete!")
    except Exception as e:
        conn.rollback()
        print(f"\nFatal Error during registration: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    register_integration_tools()
