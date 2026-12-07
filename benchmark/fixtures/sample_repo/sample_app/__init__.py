"""Sample app fixture for the AgentOptimizer benchmark workload.

A tiny order/pricing/inventory package. It is intentionally small
and deterministic: every task in the workload has a deterministic
verifier. The bugs in this fixture are the starting state for the
development workload; the holdout workload uses different bugs in
the same package shape.
"""
