#!/usr/bin/env python3
"""APScheduler periodic entry point for the yield farming agent."""

from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from src.agent import create_app, initial_state
from src.config import load_config


def run_scan():
    """Execute a single agent scan."""
    thread_id = f"scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    print(f"\n[{datetime.now(timezone.utc).isoformat()}] Starting scan: {thread_id}")

    try:
        state = initial_state()
        app = create_app(require_approval=False)
        config = {"configurable": {"thread_id": thread_id}}

        result = app.invoke(state, config)

        proposed = result.get("proposed_action")
        if proposed and proposed.get("action_type") != "no_action":
            print(f"  Action taken: {proposed.get('action_type')} - {proposed.get('reason', 'N/A')}")
        else:
            reason = proposed.get("reason", "N/A") if proposed else "No action proposed"
            print(f"  No action: {reason}")

    except Exception as e:
        print(f"  Scan failed: {e}")

    print(f"  Scan complete: {thread_id}")


def main():
    config = load_config()
    interval_hours = config.get("scan_interval_hours", 6)

    print("=" * 60)
    print("Yield Farming Agent - Scheduled Mode")
    print(f"Scan interval: every {interval_hours} hours")
    print(f"Dry run: {config.get('dry_run', True)}")
    print("=" * 60)

    # Run once immediately
    run_scan()

    # Schedule recurring scans
    scheduler = BlockingScheduler()
    scheduler.add_job(run_scan, "interval", hours=interval_hours)

    print(f"\nScheduler started. Next scan in {interval_hours} hours.")
    print("Press Ctrl+C to stop.\n")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\nScheduler stopped.")


if __name__ == "__main__":
    main()
