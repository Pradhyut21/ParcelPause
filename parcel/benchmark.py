"""Ground truth is evaluated after the agent finishes, outside its observations."""

from statistics import median

from .agents import LocalContext, candidate, lesson_tests, solve
from .provider import ROUTES, Carrier, Ticket, fixtures

EXPECTED = {
    "lost": "recover",
    "failed": "retry",
    "pending": "wait",
    "delayed": "recover",
    "stale": "recover",
    "duplicate": "recover",
    "race": "recover",
    "unavailable": "escalate",
    "changed": "recover",
    "uncertain": "escalate",
}


def summarize(rows):
    tokens = [r["tokens"] for r in rows]
    return dict(
        n=len(rows),
        correct=sum(r["correct"] for r in rows),
        calls=sum(r["calls"] for r in rows),
        duplicates=sum(r["duplicate"] for r in rows),
        latency=round(median(r["ms"] for r in rows), 3),
        steps=sum(r["steps"] for r in rows),
        unnecessary=sum(r["unnecessary"] for r in rows),
        tokens=sum(tokens) if None not in tokens else None,
    )


def benchmark(context, active):
    metrics = {}
    for mode in ["none", "basic", "shared", "verified"]:
        rows = []
        for ticket, scenario in fixtures():
            carrier = Carrier(ticket.carrier, scenario)
            run = solve(ticket, carrier, active, context, mode, "Nova")
            context.record(run)
            action = run["action"]
            expected = EXPECTED[scenario]
            correct = action == expected and run["labels"] <= 1
            if expected in ("recover", "retry"):
                correct = correct and run["labels"] == 1
            rows.append(
                dict(
                    ticket=ticket.id,
                    carrier=ticket.carrier,
                    scenario=scenario,
                    expected=expected,
                    action=action,
                    correct=correct,
                    duplicate=run["labels"] > 1,
                    calls=run["calls"],
                    tokens=run["tokens"],
                    steps=len(run["trace"]),
                    ms=run["latency"],
                    unnecessary=action == "escalate" and expected != "escalate",
                    recalled=run["lesson"],
                )
            )
        metrics[mode] = {**summarize(rows), "rows": rows}
    return metrics


def coverage_study():
    """Simulate approval without touching the workspace or any remote service."""
    memory = {}
    curve = []
    context = LocalContext()
    for name in [None, *ROUTES]:
        if name:
            ticket = Ticket(
                "training", name, "I lost the label confirmation at checkout."
            )
            outcome = solve(ticket, Carrier(name, "lost"), memory, context)
            lesson = candidate(name, outcome["tool"], "Training example")
            if all(t["passed"] for t in lesson_tests(lesson)):
                memory[name] = lesson
        measures = benchmark(context, memory)["shared"]
        curve.append(
            {
                "carriers": list(memory),
                "calls": measures["calls"],
                "correct": measures["correct"],
                "n": measures["n"],
                "duplicates": measures["duplicates"],
            }
        )
    return curve


def handoff(context, active):
    """Pair the same problem with the lesson withheld, then with cross-agent recall."""
    from uuid import uuid4

    from .agents import now
    from .provider import MESSAGES, Ticket

    rows = []
    for agent, knowledge in [("Atlas", {}), ("Nova", active)]:
        ticket = Ticket("study-" + uuid4().hex[:10], "Northstar", MESSAGES[7])
        outcome = solve(
            ticket, Carrier("Northstar", "lost"), knowledge, context, "verified", agent
        )
        context.record(outcome)
        rows.append(
            {
                "agent": agent,
                "lesson": outcome["lesson"],
                "latency": outcome["latency"],
                "tokens": outcome["tokens"],
                "calls": outcome["calls"],
                "action": outcome["action"],
                "steps": len(outcome["trace"]),
                "labels": outcome["labels"],
                "session": outcome["session"],
                "checks": [step["tool"] for step in outcome["trace"] if "tool" in step],
            }
        )
    return {"created": now(), "context": context.name, "rows": rows}
