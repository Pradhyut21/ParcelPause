"""Agents plan evidence checks. A separate execution policy controls simulated purchases."""

from dataclasses import asdict
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from .provider import SCENARIOS, TOOLS, Carrier, Ticket

ACTIONS = {
    "recover": ("Label recovered", "Use the existing label. No new purchase was made."),
    "retry": (
        "Purchase retried",
        "The original failed. A fresh rate produced one new label.",
    ),
    "wait": (
        "Awaiting confirmation",
        "Check again later. The original request is still processing.",
    ),
    "escalate": (
        "Review needed",
        "Ask a specialist to verify the transaction before buying again.",
    ),
}
POLICY = {"purchased": "recover", "not_bought": "retry", "processing": "wait"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def candidate(carrier, tool, source, version=1):
    key = f"{carrier.lower()}-v{version}"
    return dict(
        id=key,
        version=version,
        carrier=carrier,
        tool=tool,
        source=source,
        state="pending",
        created=now(),
        text=f"For {carrier} label timeouts, check the {tool} first. "
        "Recover a confirmed purchase. Retry only after confirmed non-purchase. "
        "Hold unresolved requests for verification.",
    )


def lesson_tests(lesson):
    """Check that the proposed shortcut is useful and handles a contrary result."""
    tests = []
    for situation, expected in [
        ("lost", "purchased"),
        ("failed", "not_bought"),
        ("pending", "processing"),
        ("uncertain", "unconfirmed"),
    ]:
        actual = Carrier(lesson["carrier"], situation).read(lesson["tool"])
        tests.append(
            dict(
                name=SCENARIOS[situation], passed=actual == expected, observation=actual
            )
        )
    return tests


def investigate(provider, route, step):
    evidence = "inconclusive"
    for tool in route:
        for attempt in range(2):
            evidence = provider.read(tool)
            step("Investigation", f"Read {tool}", evidence.replace("_", " "), tool=tool)
            if evidence not in {"busy", "processing"}:
                break
        if evidence in POLICY or evidence == "unconfirmed":
            return tool, evidence
    return None, evidence


def solve(
    ticket: Ticket, provider: Carrier, active, context, mode="verified", agent="Atlas"
):
    start = perf_counter()
    trace = []

    def step(actor, title, detail, **extra):
        trace.append(
            dict(
                actor=actor,
                title=title,
                detail=detail,
                time=now(),
                elapsed=round((perf_counter() - start) * 1000, 3),
                **extra,
            )
        )

    step(agent, "Open ticket", ticket.message)
    hit, stats = context.lookup(ticket, active, mode, agent)
    step(agent, "Search context", stats["detail"], sources=stats.get("sources", []))
    tool = stats.get("suggestion") or (hit["tool"] if hit else None)
    route = list(TOOLS)
    if tool in TOOLS:
        route.remove(tool)
        route.insert(0, tool)
    if hit:
        step(agent, "Recall lesson", hit["text"], lesson=hit["id"])
    selected, evidence = investigate(provider, route, step)
    action = POLICY.get(evidence, "escalate")
    # Verification is an additional read beyond the common safety check.
    if mode == "verified" and action == "retry":
        evidence = provider.read(selected)
        step("Verification", "Recheck before purchase", evidence.replace("_", " "))
        action = POLICY.get(evidence, "escalate")
    if action == "retry":
        provider.retry(evidence, ticket.id)
    label, message = ACTIONS[action]
    alternative = {
        "recover": "A new purchase could duplicate the confirmed label.",
        "retry": "There is no label to recover. A confirmed negative permits one purchase.",
        "wait": "The pending request could still complete. Buying again risks a duplicate.",
        "escalate": "Evidence is incomplete. Neither recovery nor a new purchase is authorized.",
    }
    step("Resolution", label, message + " " + alternative[action])
    return dict(
        id=uuid4().hex,
        ticket=asdict(ticket),
        action=action,
        title=label,
        message=message,
        trace=trace,
        lesson=hit["id"] if hit else None,
        agent=agent,
        created=now(),
        evidence=evidence,
        tool=selected,
        labels=len(provider.labels),
        calls=len(provider.events) - provider.events.count("webhook"),
        tokens=stats.get("tokens"),
        input_tokens=stats.get("input_tokens"),
        output_tokens=stats.get("output_tokens"),
        mode=mode,
        context=context.name,
        session=stats.get("session"),
        latency=round((perf_counter() - start) * 1000, 3),
    )


class LocalContext:
    name = "Local simulator"

    def lookup(self, ticket, active, mode, agent):
        if mode == "none":
            return None, {"detail": "Direct investigation without retrieved guidance."}
        if mode == "basic":
            return None, {
                "detail": "Static guide matched a label timeout. Check transaction status.",
                "suggestion": "transaction",
            }
        lesson = active.get(ticket.carrier)
        detail = (
            "Reviewed lesson found."
            if lesson
            else "No approved lesson. Check all sources."
        )
        return lesson, {"detail": detail, "sources": [lesson["id"]] if lesson else []}

    def record(self, run):
        return None
