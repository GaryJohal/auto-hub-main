"""
migrate_json_to_db.py
---------------------
One-shot script: reads ticket_audits.json and halo_tickets.json from the
data/ directory and inserts all records into PostgreSQL.

Safe to run multiple times — uses ON CONFLICT DO NOTHING so existing rows
are never overwritten.

Usage:
    python migrate_json_to_db.py
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import psycopg2
import psycopg2.extras

DATA_DIR       = Path(__file__).parent / "data"
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _run_schema(cur) -> None:
    sql = (MIGRATIONS_DIR / "001_ticket_qa.sql").read_text()
    cur.execute(sql)


def _connect():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "agent_rbac"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", "password"),
    )


def migrate_ticket_audits(cur) -> int:
    path = DATA_DIR / "ticket_audits.json"
    if not path.exists():
        print("  ticket_audits.json not found — skipping")
        return 0

    audits = json.loads(path.read_text(encoding="utf-8"))
    inserted = 0
    for a in audits:
        cur.execute(
            """
            INSERT INTO ticket_audits (
                audit_id, source, audit_type, ticket_id, ticket_title,
                client_name, team, agent_id, technician, audited_at,
                summary, recommendations, scores,
                total_score, max_score, max_possible, percentage, grade
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            ON CONFLICT (audit_id) DO NOTHING
            """,
            (
                a.get("audit_id"),
                a.get("source"),
                a.get("audit_type", "ticket"),
                a.get("ticket_id"),
                a.get("ticket_title"),
                a.get("client_name"),
                a.get("team"),
                a.get("agent_id"),
                a.get("technician"),
                a.get("audited_at"),
                psycopg2.extras.Json(a.get("summary") or []),
                psycopg2.extras.Json(a.get("recommendations") or []),
                psycopg2.extras.Json(a.get("scores") or {}),
                a.get("total_score"),
                a.get("max_score"),
                a.get("max_possible"),
                a.get("percentage"),
                a.get("grade"),
            ),
        )
        inserted += cur.rowcount
    return inserted


def migrate_halo_tickets(cur) -> int:
    path = DATA_DIR / "halo_tickets.json"
    if not path.exists():
        print("  halo_tickets.json not found — skipping")
        return 0

    tickets = json.loads(path.read_text(encoding="utf-8"))
    if not tickets:
        print("  halo_tickets.json is empty — skipping")
        return 0

    inserted = 0
    for t in tickets:
        cur.execute(
            """
            INSERT INTO halo_alerts (
                id, type, dedup_key, halo_ticket_id, halo_ticket_ref,
                summary, created_at,
                trigger_type, run_start_audit_id,
                agent_id, agent_name, streak_length, ticket_ids, score_range,
                method, client_name, opportunity, ticket_count
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s,
                %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s
            )
            ON CONFLICT (id) DO NOTHING
            """,
            (
                t.get("id"),
                t.get("type"),
                t.get("dedup_key"),
                t.get("halo_ticket_id"),
                t.get("halo_ticket_ref"),
                t.get("summary"),
                t.get("created_at"),
                t.get("trigger_type"),
                t.get("run_start_audit_id"),
                t.get("agent_id"),
                t.get("agent_name"),
                t.get("streak_length"),
                psycopg2.extras.Json(t.get("ticket_ids") or []),
                psycopg2.extras.Json(t.get("score_range")),
                t.get("method"),
                t.get("client_name"),
                t.get("opportunity"),
                t.get("ticket_count"),
            ),
        )
        inserted += cur.rowcount
    return inserted


if __name__ == "__main__":
    print("Connecting to database...")
    try:
        conn = _connect()
    except Exception as e:
        print(f"Failed to connect: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        with conn.cursor() as cur:
            print("Creating tables if not exists...")
            _run_schema(cur)

            print("Migrating ticket_audits.json...")
            audit_count = migrate_ticket_audits(cur)

            print("Migrating halo_tickets.json...")
            alert_count = migrate_halo_tickets(cur)

        conn.commit()
        print(f"\nDone.")
        print(f"  ticket_audits inserted : {audit_count}")
        print(f"  halo_alerts inserted   : {alert_count}")
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()
