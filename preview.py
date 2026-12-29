"""Build a public, credential-free replay from the actual local decision engine."""

import json
from pathlib import Path

from parcel.agents import LocalContext, candidate, lesson_tests, solve
from parcel.provider import Carrier, MESSAGES, ROUTES, SCENARIOS, Ticket


def examples():
    data = {}
    for name, tool in ROUTES.items():
        lesson = candidate(name, tool, "Demonstration")
        assert all(check["passed"] for check in lesson_tests(lesson))
        lesson["state"] = "active"
        cases = {}
        for scenario in SCENARIOS:
            outcomes = []
            for active in ({}, {name: lesson}):
                run = solve(
                    Ticket("demo", name, MESSAGES[0]),
                    Carrier(name, scenario),
                    active,
                    LocalContext(),
                )
                outcomes.append({
                    **{key: run[key] for key in ("title", "message", "calls", "labels")},
                    "trace": [[s["title"], s["detail"]] for s in run["trace"]],
                })
            cases[scenario] = outcomes
        data[name] = {"lesson": lesson["text"], "cases": cases}
    return {"scenarios": SCENARIOS, "data": data, "message": MESSAGES[0]}


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    dest = root / "out"
    dest.mkdir(exist_ok=True)
    source = (root / "preview.html").read_text(encoding="utf-8")
    payload = json.dumps(examples(), ensure_ascii=False).replace("<", r"\u003c")
    (dest / "index.html").write_text(source.replace("/*DEMO*/null", payload), encoding="utf-8")
