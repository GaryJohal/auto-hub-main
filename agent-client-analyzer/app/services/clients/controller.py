import importlib
import re
import json
import psycopg2.extras
from typing import Dict, Any, List
from app.utils.db import get_db_connection

def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z0-9]+', '-', text)
    return text.strip('-')

def get_active_source(agent_name: str) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            q_config = """
            SELECT c.config_value 
            FROM public.agent_configs c
            JOIN public.agents a ON c.agent_id = a.id
            WHERE a.name = %s AND c.config_key = 'CLIENT_SOURCE';
            """
            cur.execute(q_config, (agent_name,))
            row = cur.fetchone()
            if not row:
                return {"success": True, "source": "unknown"}
            
            source_value = row[0]
            if isinstance(source_value, dict) and "value" in source_value:
                source_value = source_value["value"]
            elif isinstance(source_value, str) and source_value.startswith('{'):
                try:
                    parsed = json.loads(source_value)
                    if "value" in parsed:
                        source_value = parsed["value"]
                except:
                    pass
                
            clean_source = str(source_value).replace('-', '').replace(' ', '')
            
            q_source = """
            SELECT integration_path 
            FROM agent_client_analyzer.integration_sources
            WHERE REPLACE(integration_path, '-', '') ILIKE %s
            LIMIT 1;
            """
            cur.execute(q_source, (f"%{clean_source}%",))
            s_row = cur.fetchone()
            if s_row:
                slug = s_row[0].split('/')[-1]
                return {"success": True, "source": slug}
                
            return {"success": True, "source": str(source_value).lower()}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def sync_clients(agent_name: str, params: dict = None) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # 1. Look up CLIENT_SOURCE config for this agent
            q_config = """
            SELECT c.config_value 
            FROM public.agent_configs c
            JOIN public.agents a ON c.agent_id = a.id
            WHERE a.name = %s AND c.config_key = 'CLIENT_SOURCE';
            """
            cur.execute(q_config, (agent_name,))
            row = cur.fetchone()
            if not row:
                return {"success": False, "error": "CLIENT_SOURCE configuration is not set for this agent."}
            
            source_value = row[0]
            if isinstance(source_value, dict) and "value" in source_value:
                source_value = source_value["value"]
            elif isinstance(source_value, str) and source_value.startswith('{'):
                try:
                    parsed = json.loads(source_value)
                    if "value" in parsed:
                        source_value = parsed["value"]
                except:
                    pass
                
            clean_source = str(source_value).replace('-', '').replace(' ', '')
            
            # 2. Query integration sources
            q_source = """
            SELECT integration_path, can_sync_clients
            FROM agent_client_analyzer.integration_sources
            WHERE REPLACE(integration_path, '-', '') ILIKE %s
            LIMIT 1;
            """
            cur.execute(q_source, (f"%{clean_source}%",))
            source_row = cur.fetchone()
            
            if not source_row:
                return {"success": False, "error": f"Integration source mapping for config value '{source_value}' not found."}
                
            integration_path, can_sync_clients = source_row
            
            if not can_sync_clients:
                return {"success": False, "error": f"Integration source '{source_value}' is not configured to support syncing clients (can_sync_clients=False)."}
                
            # 3. Dynamic Import of the Tools Module
            # Convert path (e.g., 'integrations/halopsa') to module namespace ('app.integrations.halopsa.tools')
            module_name = f"app.{integration_path.replace('/', '.')}.tools"
            try:
                module = importlib.import_module(module_name)
            except ImportError as e:
                return {"success": False, "error": f"Could not load tools module for {source_value} at {module_name}: {str(e)}"}
                
            if not hasattr(module, 'get_clients'):
                return {"success": False, "error": f"'get_clients' tool function is missing in {source_value}."}
                
            # Execute dynamically
            print(f"Dynamically executing get_clients() from {module_name} with params: {params}")
            if params:
                result = module.get_clients(**params)
            else:
                result = module.get_clients()
            
            # Return raw response to frontend
            return result
                
    except Exception as e:
        return {"success": False, "error": f"Client Sync Error: {str(e)}"}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def import_clients(agent_name: str, clients_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # 1. Look up CLIENT_SOURCE config to know which integration we are using
            q_config = """
            SELECT c.config_value 
            FROM public.agent_configs c
            JOIN public.agents a ON c.agent_id = a.id
            WHERE a.name = %s AND c.config_key = 'CLIENT_SOURCE';
            """
            cur.execute(q_config, (agent_name,))
            row = cur.fetchone()
            if not row:
                return {"success": False, "error": "CLIENT_SOURCE configuration is not set for this agent."}
            
            source_value = row[0]
            if isinstance(source_value, dict) and "value" in source_value:
                source_value = source_value["value"]
            elif isinstance(source_value, str) and source_value.startswith('{'):
                try:
                    parsed = json.loads(source_value)
                    if "value" in parsed:
                        source_value = parsed["value"]
                except:
                    pass
                
            clean_source = str(source_value).replace('-', '').replace(' ', '')
            
            # 2. Get integration_source_id and source_agent_integration_id
            q_ids = """
            SELECT s.id AS integration_source_id, ai.id AS source_agent_integration_id
            FROM agent_client_analyzer.integration_sources s
            JOIN agent_client_analyzer.agent_integrations ai ON ai.definition_id = s.integration_definition_id
            JOIN public.agents a ON ai.agent_id = a.id
            WHERE a.name = %s AND REPLACE(s.integration_path, '-', '') ILIKE %s
            LIMIT 1;
            """
            cur.execute(q_ids, (agent_name, f"%{clean_source}%"))
            ids_row = cur.fetchone()
            if not ids_row:
                return {"success": False, "error": f"Active agent integration for '{source_value}' not found or active."}
                
            integration_source_id, source_agent_integration_id = ids_row
            
            # 3. Upsert clients
            upsert_count = 0
            for client in clients_data:
                source_client_id = str(client.get('id', ''))
                client_name = client.get('name', 'Unknown Client')
                if not source_client_id:
                    continue
                    
                client_slug = slugify(client_name)
                client_slug = f"{client_slug}-{source_client_id}"
                
                q_upsert = """
                INSERT INTO agent_client_analyzer.clients 
                (name, slug, integration_source_id, source_agent_integration_id, source_client_id, source_metadata)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (source_agent_integration_id, source_client_id) 
                DO UPDATE SET 
                    name = EXCLUDED.name,
                    source_metadata = EXCLUDED.source_metadata,
                    updated_at = NOW();
                """
                cur.execute(q_upsert, (
                    client_name, 
                    client_slug, 
                    integration_source_id, 
                    source_agent_integration_id, 
                    source_client_id, 
                    json.dumps(client)
                ))
                upsert_count += 1
                
            conn.commit()
            return {"success": True, "message": f"Successfully imported {upsert_count} clients."}
            
    except Exception as e:
        if 'conn' in locals() and conn:
            conn.rollback()
        return {"success": False, "error": f"Import Error: {str(e)}"}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_imported_clients(agent_name: str) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            q = """
            SELECT c.id, c.name, c.slug, c.source_client_id, s.integration_path, d.display_name as integration_name, COUNT(cm.id)
            FROM agent_client_analyzer.clients c
            LEFT JOIN agent_client_analyzer.client_metrics cm on cm.client_id = c.id
            JOIN agent_client_analyzer.agent_integrations ai ON c.source_agent_integration_id = ai.id
            JOIN agent_client_analyzer.integration_sources s ON c.integration_source_id = s.id
            JOIN agent_client_analyzer.integration_definitions d ON ai.definition_id = d.id
            JOIN public.agents a ON ai.agent_id = a.id
            WHERE a.name = %s
            GROUP BY c.id, c.name, c.slug, c.source_client_id, s.integration_path, d.display_name
            ORDER BY c.name ASC;
            """
            cur.execute(q, (agent_name,))
            rows = cur.fetchall()
            return {"success": True, "data": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def delete_client(agent_name: str, client_id: int) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Look up agent id to ensure the client actually belongs to this agent
            q_agent = "SELECT id FROM public.agents WHERE name = %s;"
            cur.execute(q_agent, (agent_name,))
            agent_row = cur.fetchone()
            if not agent_row:
                 return {"success": False, "error": "Agent not found."}
            
            # Use inner joins to delete strictly clients mapped to this agent via integrations
            q_del = """
            DELETE FROM agent_client_analyzer.clients c
            USING agent_client_analyzer.agent_integrations ai
            WHERE c.source_agent_integration_id = ai.id
            AND ai.agent_id = %s
            AND c.id = %s
            RETURNING c.id;
            """
            cur.execute(q_del, (agent_row[0], client_id))
            deleted = cur.fetchone()
            
            if deleted:
                conn.commit()
                return {"success": True, "message": "Client removed successfully."}
            else:
                conn.rollback()
                return {"success": False, "error": "Client not found or unmanaged by this agent."}
    except Exception as e:
        if 'conn' in locals() and conn:
            conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        if 'conn' in locals() and conn:
            conn.close()
