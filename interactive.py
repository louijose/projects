#!/usr/bin/env python3
"""Interactive entry point with human-in-the-loop approval gate."""

import sys
from datetime import datetime, timezone

from src.agent import create_app, initial_state
from src.utils.formatting import format_proposal, format_execution_result


def main():
    print("=" * 60)
    print("Yield Farming Agent - Interactive Mode")
    print(f"Started at: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 60)

    state = initial_state(config_overrides={"require_approval": True})

    if state["config"].get("dry_run", True):
        print("[MODE: DRY RUN with approval gate]")
    else:
        print("[MODE: LIVE with approval gate]")

    print("=" * 60)

    app = create_app(require_approval=True)

    thread_id = f"interactive-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    config = {"configurable": {"thread_id": thread_id}}

    print("\nRunning agent (will pause at approval gate)...\n")

    try:
        # Run until interrupt at approval_gate
        result = app.invoke(state, config)
    except Exception as e:
        print(f"\nAgent failed: {e}")
        sys.exit(1)

    # Check if we hit the approval gate
    proposed = result.get("proposed_action")
    if not proposed or proposed.get("action_type") == "no_action":
        print("\nNo rebalance proposed. Nothing to approve.")
        return

    # Show proposed trade to user
    print("\n" + format_proposal(proposed))

    # Get user input
    while True:
        choice = input("\nApprove this trade? [y]es / [n]o / [q]uit: ").strip().lower()

        if choice in ("y", "yes"):
            print("\nResuming agent with approval...")
            result = app.invoke(None, config)
            break
        elif choice in ("n", "no"):
            print("\nTrade cancelled.")
            app.update_state(config, {"proposed_action": None})
            result = app.invoke(None, config)
            break
        elif choice in ("q", "quit"):
            print("\nExiting without action.")
            return
        else:
            print("Invalid choice. Enter y, n, or q.")

    # Print final result
    print("\n" + "=" * 60)
    print("RESULT")
    print("=" * 60)

    exec_status = result.get("execution_status")
    if exec_status:
        print(format_execution_result(exec_status))

    print(f"\nThread ID: {thread_id}")


if __name__ == "__main__":
    main()
