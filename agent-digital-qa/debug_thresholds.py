#!/usr/bin/env python3
"""Debug script to understand threshold analysis results."""

from collections import defaultdict
from services.threshold_service import (
    _find_streak_triggers,
    _find_volume_triggers,
    _find_average_triggers,
    _find_bottom_performer_triggers,
    _find_client_coaching_triggers,
    _group_by_agent,
    _avg,
    COACHING_SCORE_THRESHOLD,
)
from services.storage_service import load_audits, load_halo_tickets


def main():
    audits = load_audits()
    threshold = 80.0

    all_pcts = [a.get("percentage", 0) for a in audits]
    global_avg = _avg(all_pcts)

    print(f"Total audits: {len(audits)}")
    print(f"Global average: {global_avg}%")
    print(f"Coaching threshold: {threshold}%")
    print(f"Below threshold: {len([a for a in audits if (a.get('percentage') or 0) < threshold])}")
    print()

    # Existing alerts
    existing = load_halo_tickets()
    existing_keys = {a.get("dedup_key") for a in existing}
    print(f"Existing alerts: {len(existing)}")
    print(f"Existing dedup_keys: {existing_keys}")
    print()

    # Check per-engineer triggers
    print("=" * 60)
    print("PER-ENGINEER COACHING TRIGGERS:")
    print("=" * 60)

    total_triggers = 0
    would_skip = 0

    for agent_id, eng_audits in _group_by_agent(audits).items():
        tech = eng_audits[0].get("technician", "Unknown")

        triggers = (
            _find_streak_triggers(eng_audits, threshold)
            + _find_volume_triggers(eng_audits, threshold)
            + _find_average_triggers(eng_audits, threshold - 10)
            + _find_bottom_performer_triggers(eng_audits, global_avg, threshold)
        )

        if triggers:
            for t in triggers:
                dedup = f"coaching_{t['trigger']}_{agent_id}_{t['run_start_audit_id']}"
                skip = dedup in existing_keys
                if skip:
                    would_skip += 1
                print(f"  {tech[:20]:<20} | {t['trigger']:<16} | skip={skip}")
                total_triggers += 1

    print()
    print(f"Total per-engineer triggers: {total_triggers}")
    print(f"Would skip (already exists): {would_skip}")
    print(f"New alerts would be created: {total_triggers - would_skip}")
    print()

    # Check client-level triggers
    print("=" * 60)
    print("CLIENT-LEVEL COACHING TRIGGERS:")
    print("=" * 60)

    client_triggers = _find_client_coaching_triggers(audits, threshold)
    print(f"Client triggers found: {len(client_triggers)}")
    for t in client_triggers[:10]:
        client = t.get("client_name", "Unknown")
        dedup = f"coaching_client_{client}"
        skip = dedup in existing_keys
        tickets_count = len(t.get("tickets", []))
        print(f"  {client[:30]:<30} | {tickets_count} bad tickets | skip={skip}")

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Engineer coaching triggers: {total_triggers}")
    print(f"Client coaching triggers: {len(client_triggers)}")
    new_client = len([t for t in client_triggers if "coaching_client_" + t.get("client_name", "") not in existing_keys])
    print(f"Total potential NEW coaching alerts: {total_triggers - would_skip + new_client}")


if __name__ == "__main__":
    main()
