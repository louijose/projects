"""Human-in-the-loop approval checkpoint.

The actual interrupt is handled by LangGraph's interrupt_before mechanism
at graph compile time. This node is a passthrough.
"""

from src.state import YieldFarmState


def approval_gate(state: YieldFarmState) -> dict:
    """Passthrough node. Interrupt happens via compile(interrupt_before=["approval_gate"]).

    When the human resumes:
    - Continue (approve): graph proceeds to executor
    - Set proposed_action=None: graph skips to END
    - Modify proposed_action: graph proceeds with modified trade
    """
    return {}
