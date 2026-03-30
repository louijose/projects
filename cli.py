#!/usr/bin/env python3
"""Manual single-run entry point for the yield farming agent."""

import sys
from datetime import datetime, timezone

from src.agent import create_app, initial_state
from src.utils.formatting import format_proposal, format_execution_result


def main():
    print("=" * 60)
    print("Yield Farming Agent - Manual Run")
    print(f"Started at: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 60)

    state = initial_state()

    if state["config"].get("dry_run", True):
        print("[MODE: DRY RUN - no transactions will be sent]")
    else:
        print("[MODE: LIVE - transactions WILL be sent]")

    print(f"Target chains: {state['config'].get('target_chains', [])}")
    print(f"Min APY delta: {state['config'].get('min_apy_delta', 2.0)}%")
    print(f"Max gas: ${state['config'].get('max_gas_usd', 10.0)}")
    print("=" * 60)

    app = create_app(require_approval=False)

    thread_id = f"cli-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    config = {"configurable": {"thread_id": thread_id}}

    print("\nRunning agent...\n")

    try:
        result = app.invoke(state, config)
    except Exception as e:
        print(f"\nAgent failed with error: {e}")
        sys.exit(1)

    # Print final report
    print("\n" + "=" * 60)
    print("FINAL REPORT")
    print("=" * 60)

    proposed = result.get("proposed_action")
    if proposed:
        print(format_proposal(proposed))
    else:
        print("No action was proposed.")

    exec_status = result.get("execution_status")
    if exec_status:
        print(format_execution_result(exec_status))

    print(f"\nThread ID: {thread_id}")
    print("=" * 60)


if __name__ == "__main__":
    main()
