"""Execution guidance, not a command interceptor."""
def execution_policy(decision, failures=0):
    if type(failures) is not int or failures<0:
        raise ValueError("Invalid failure count")
    complex_task=decision.get("category") in ("engineering","risk_sensitive","unknown")
    pressure=decision.get("usage_pressure") in ("high","critical")
    return {"decomposition":"verified milestones" if complex_task else "single bounded outcome",
            "scope":"smallest complete change; reuse existing functionality",
            "dependencies":"add only when justified",
            "delegation":"avoid optional delegation" if pressure else "only independent justified work",
            "settled_decisions":"reuse verified decisions; revisit if evidence changes",
            "retry":{"action":"stop identical retry; classify failure, inspect evidence, change approach" if failures>=2 else "inspect failure before retry",
                     "automatic_retries":0},
            "verification":"all user-required, project-required and risk-required checks; focused checks during development, integration checks when warranted",
            "required_checks_preserved":True,"fixed_tool_call_limit":None,
            "optional_work":"defer speculative exploration and duplicate optional verification" if pressure else "as needed",
            "automatic_enforcement":False}