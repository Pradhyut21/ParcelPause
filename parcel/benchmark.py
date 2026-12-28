"""Ground truth is evaluated after the agent finishes, outside its observations."""
from statistics import median
from .agents import solve
from .provider import Carrier, fixtures

EXPECTED = {
    "lost": "recover", "failed": "retry", "pending": "wait", "delayed": "recover",
    "stale": "recover", "duplicate": "recover", "race": "recover",
    "unavailable": "escalate", "changed": "recover", "uncertain": "escalate"
}


def summarize(rows):
    tokens = [r["tokens"] for r in rows]
    return dict(n=len(rows), correct=sum(r["correct"] for r in rows),
                calls=sum(r["calls"] for r in rows), duplicates=sum(r["duplicate"] for r in rows),
                latency=round(median(r["ms"] for r in rows), 3),
                steps=sum(r["steps"] for r in rows),
                unnecessary=sum(r["unnecessary"] for r in rows),
                tokens=sum(tokens) if None not in tokens else None)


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
            rows.append(dict(ticket=ticket.id, carrier=ticket.carrier, scenario=scenario,
                             expected=expected, action=action, correct=correct,
                             duplicate=run["labels"] > 1, calls=run["calls"], tokens=run["tokens"],
                             steps=len(run["trace"]), ms=run["latency"],
                             unnecessary=action == "escalate" and expected != "escalate",
                             recalled=run["lesson"]))
        metrics[mode] = {**summarize(rows), "rows": rows}
    return metrics
