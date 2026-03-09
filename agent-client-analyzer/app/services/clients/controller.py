import importlib
import re
import json
import psycopg2.extras
from typing import Dict, Any, List
from app.utils.db import get_db_connection
from app.integrations.connectwise.tools import search_companies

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

def import_clients(
    agent_name: str, 
    clients_data: List[Dict[str, Any]],
    sync_with_connectwise: bool = False
) -> Dict[str, Any]:
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # 1. Look up CLIENT_SOURCE config
            q_config = """
            SELECT c.config_value 
            FROM public.agent_configs c
            JOIN public.agents a ON c.agent_id = a.id
            WHERE a.name = %s AND c.config_key = 'CLIENT_SOURCE';
            """
            cur.execute(q_config, (agent_name,))
            row = cur.fetchone()
            if not row or len(row) < 1:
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
            if not ids_row or len(ids_row) < 2:
                return {
                    "success": False, 
                    "error": f"Active agent integration for '{source_value}' not found.",
                    "debug": {"ids_row": str(ids_row), "clean_source": clean_source}
                }
            
            integration_source_id    = ids_row[0]
            source_agent_integration_id = ids_row[1]

            # 2b. If syncing with CW, get the CW integration_source_id separately
            cw_integration_source_id = None
            if sync_with_connectwise:
                clean_cw = "connectwise"
                q_cw = """
                SELECT s.id
                FROM agent_client_analyzer.integration_sources s
                JOIN agent_client_analyzer.agent_integrations ai ON ai.definition_id = s.integration_definition_id
                JOIN public.agents a ON ai.agent_id = a.id
                WHERE a.name = %s AND REPLACE(s.integration_path, '-', '') ILIKE %s
                LIMIT 1;
                """
                cur.execute(q_cw, (agent_name, f"%{clean_cw}%"))
                cw_row = cur.fetchone()
                if not cw_row or len(cw_row) < 1:
                    return {
                        "success": False, 
                        "error": "ConnectWise integration not found or not active for this agent.",
                        "debug": {"agent_name": agent_name}
                    }
                cw_integration_source_id = cw_row[0]

            # 3. Upsert clients + populate client_source_identities
            upsert_count  = 0
            cw_sync_results = []

            for client in clients_data:
                source_client_id = str(client.get('id', ''))
                client_name      = client.get('name', 'Unknown Client')
                if not source_client_id:
                    continue
                    
                client_slug = slugify(client_name)
                client_slug = f"{client_slug}-{source_client_id}"
                
                # 3a. Upsert into clients
                q_upsert = """
                INSERT INTO agent_client_analyzer.clients 
                (name, slug, integration_source_id, source_agent_integration_id, source_client_id, source_metadata)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (source_agent_integration_id, source_client_id) 
                DO UPDATE SET 
                    name = EXCLUDED.name,
                    source_metadata = EXCLUDED.source_metadata,
                    updated_at = NOW()
                RETURNING id;
                """
                cur.execute(q_upsert, (
                    client_name, 
                    client_slug, 
                    integration_source_id, 
                    source_agent_integration_id, 
                    source_client_id, 
                    json.dumps(client)
                ))
                client_row = cur.fetchone()
                if not client_row or len(client_row) < 1:
                    continue
                client_id = client_row[0]

                # 3b. Upsert primary source identity
                q_identity = """
                INSERT INTO agent_client_analyzer.client_source_identities
                (client_id, integration_id, source_id, source_name, extra_data, confidence, matched_by, matched_at, is_primary)
                VALUES (%s, %s, %s, %s, %s, 1.0, 'auto', NOW(), TRUE)
                ON CONFLICT (integration_id, source_id)
                DO UPDATE SET
                    source_name = EXCLUDED.source_name,
                    extra_data  = EXCLUDED.extra_data,
                    matched_at  = NOW();
                """
                cur.execute(q_identity, (
                    client_id,
                    integration_source_id,
                    source_client_id,
                    client_name,
                    json.dumps({"slug": client_slug}),
                ))

                # 3c. CW sync — progressive word-trimming exact match
                if sync_with_connectwise and cw_integration_source_id:
                    cw_match = _find_and_sync_cw_client(
                        cur=cur,
                        client_id=client_id,
                        client_name=client_name,
                        cw_integration_source_id=cw_integration_source_id,
                    )
                    cw_sync_results.append({
                        "client_id":   client_id,
                        "client_name": client_name,
                        **cw_match,
                    })

                upsert_count += 1
                
            conn.commit()

            result = {"success": True, "message": f"Successfully imported {upsert_count} clients."}
            if sync_with_connectwise:
                matched   = sum(1 for r in cw_sync_results if r.get("status") == "matched")
                unmatched = sum(1 for r in cw_sync_results if r.get("status") == "no_match")
                result["cw_sync"] = {
                    "matched":   matched,
                    "unmatched": unmatched,
                    "details":   cw_sync_results,
                }
            return result
            
    except Exception as e:
        if 'conn' in locals() and conn:
            conn.rollback()
        import traceback
        return {
            "success": False, 
            "error": f"Import Error: {str(e)}",
            "traceback": traceback.format_exc()   # <-- remove after debugging
        }
    finally:
        if 'conn' in locals() and conn:
            conn.close()


def _find_and_sync_cw_client(
    cur,
    client_id: int,
    client_name: str,
    cw_integration_source_id: int,
) -> Dict[str, Any]:
    """
    Progressive word-trimming exact match against ConnectWise.
    search_companies returns: {"success": bool, "status_code": int, "data": [...], "error": ...}
    """
    words = client_name.strip().split()

    for i in range(len(words), 0, -1):
        search_name = " ".join(words[:i])

        try:
            result = search_companies(
                conditions=f'name = "{search_name}"',
                page=1,
                page_size=2,
                fields="id,name,identifier,status",
            )
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "searched_name": search_name
            }

        # search_companies → get_companies → _make_api_request
        # always returns {"success": bool, "data": [...], ...}
        if not result.get("success"):
            return {
                "status":        "error",
                "error":         result.get("error", "CW API call failed"),
                "searched_name": search_name,
                "status_code":   result.get("status_code"),
            }

        companies = result.get("data") or []

        # data can be a list or a single dict on some CW endpoints — normalise
        if isinstance(companies, dict):
            companies = [companies]
        elif not isinstance(companies, list):
            companies = []

        if len(companies) == 1:
            cw_company     = companies[0]
            cw_source_id   = str(cw_company.get("id", ""))
            cw_source_name = cw_company.get("name", search_name)

            if not cw_source_id:
                return {
                    "status": "error",
                    "error":  "CW company missing id field",
                    "raw":    cw_company,
                }

            words_trimmed = len(words) - i
            confidence    = round(max(0.5, 1.0 - (words_trimmed * 0.05)), 3)

            q_cw_identity = """
            INSERT INTO agent_client_analyzer.client_source_identities
            (client_id, integration_id, source_id, source_name, extra_data, 
             confidence, matched_by, matched_at, is_primary)
            VALUES (%s, %s, %s, %s, %s, %s, 'auto:cw_name_trim', NOW(), FALSE)
            ON CONFLICT (integration_id, source_id) DO UPDATE SET
                source_name = EXCLUDED.source_name,
                extra_data  = EXCLUDED.extra_data,
                confidence  = EXCLUDED.confidence,
                matched_at  = NOW();
            """
            cur.execute(q_cw_identity, (
                client_id,
                cw_integration_source_id,
                cw_source_id,
                cw_source_name,
                json.dumps({
                    "identifier":    cw_company.get("identifier"),
                    "status": cw_company.get("status", {}).get("name") if isinstance(cw_company.get("status"), dict) else str(cw_company.get("status", "")),
                    "matched_as":    search_name,
                    "original_name": client_name,
                    "words_trimmed": words_trimmed,
                }),
                confidence,
            ))

            return {
                "status":        "matched",
                "cw_id":         cw_source_id,
                "cw_name":       cw_source_name,
                "matched_as":    search_name,
                "words_trimmed": words_trimmed,
                "confidence":    confidence,
            }

        elif len(companies) > 1:
            # Ambiguous — multiple CW companies match, don't guess
            return {
                "status":        "ambiguous",
                "searched_name": search_name,
                "match_count":   len(companies),
            }

        # 0 results — trim last word and retry

    return {"status": "no_match", "searched_name": client_name}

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
