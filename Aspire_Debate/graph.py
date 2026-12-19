from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .provider import PinnedModelUnavailable


class State(TypedDict):
    number: int
    positions: dict
    check: dict
    stop: str


async def run(debate):
    async def check(state):
        n = state["number"]
        report = await debate.check(n, state["positions"])
        stop = ""
        carried = any(p["source"] == "carried" for p in state["positions"].values())
        if report["detection_error"] == PinnedModelUnavailable.__name__:
            stop = "model_unavailable"
        elif not report["conflicts"] and not report["detection_error"] and not carried:
            stop = "consensus"
        elif (
            report.get("groups")
            and not report["detection_error"]
            and not carried
            and all(g["needs"] for g in report["groups"].values())
        ):
            stop = "evidence_required"
        elif n >= debate.limit:
            stop = "round_limit"
        return {"check": report, "stop": stop}

    async def revise(state):
        n = state["number"] + 1
        replies = await debate.round(n, state["positions"], state["check"])
        return {"number": n, "positions": replies}

    graph = StateGraph(State)
    graph.add_node("check", check)
    graph.add_node("revise", revise)
    graph.add_edge(START, "check")
    graph.add_conditional_edges(
        "check", lambda s: END if s["stop"] else "revise", [END, "revise"]
    )
    graph.add_edge("revise", "check")
    return await graph.compile().ainvoke(
        {"number": 0, "positions": debate.data["positions"]}
    )
