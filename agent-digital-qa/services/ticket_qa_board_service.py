"""
ticket_qa_board_service.py
--------------------------
Service layer for Ticket QA board whitelist and global config toggles
(auto-audit on close, upsell detection).
"""

import logging

from services.db import get_db

logger = logging.getLogger("ticket_qa_board")


# ── Board whitelist ──────────────────────────────────────────────────────────

def get_ticket_qa_boards() -> list[dict]:
    """Return all configured boards ordered by name."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ticket_qa_boards ORDER BY board_name")
            return [dict(r) for r in cur.fetchall()]


def set_ticket_qa_board_enabled(board_name: str, is_enabled: bool) -> dict:
    """Enable or disable a board. Raises ValueError if the board doesn't exist."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """UPDATE ticket_qa_boards
                   SET is_enabled = %s, updated_at = NOW()
                   WHERE board_name = %s
                   RETURNING *""",
                (is_enabled, board_name),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Board '{board_name}' not found in the configured list")
            return dict(row)


def is_board_auditable(team_name: str | None) -> bool:
    """
    Strict whitelist check — returns True only if the board is explicitly enabled.
    If no boards are configured at all, returns False (nothing is audited).
    """
    if not team_name:
        return False
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT is_enabled FROM ticket_qa_boards WHERE board_name = %s",
                (team_name,),
            )
            row = cur.fetchone()
            if not row:
                logger.debug(f"Board '{team_name}' not in whitelist — skipping audit")
                return False
            return bool(row["is_enabled"])


# ── Global config ────────────────────────────────────────────────────────────

def get_ticket_qa_global_config() -> dict:
    """Return the global Ticket QA feature toggles."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT auto_audit_enabled, upsell_enabled FROM ticket_qa_global_config WHERE id = 1"
            )
            row = cur.fetchone()
            if row:
                return {
                    "auto_audit_enabled": bool(row["auto_audit_enabled"]),
                    "upsell_enabled":     bool(row["upsell_enabled"]),
                }
            return {"auto_audit_enabled": True, "upsell_enabled": True}


def update_ticket_qa_global_config(auto_audit_enabled: bool, upsell_enabled: bool) -> dict:
    """Persist the global Ticket QA feature toggles."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO ticket_qa_global_config (id, auto_audit_enabled, upsell_enabled, updated_at)
                   VALUES (1, %s, %s, NOW())
                   ON CONFLICT (id) DO UPDATE
                     SET auto_audit_enabled = EXCLUDED.auto_audit_enabled,
                         upsell_enabled     = EXCLUDED.upsell_enabled,
                         updated_at         = NOW()
                   RETURNING auto_audit_enabled, upsell_enabled""",
                (auto_audit_enabled, upsell_enabled),
            )
            row = cur.fetchone()
            return {
                "auto_audit_enabled": bool(row["auto_audit_enabled"]),
                "upsell_enabled":     bool(row["upsell_enabled"]),
            }
