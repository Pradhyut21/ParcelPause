"""A synthetic carrier. Only read() exposes provider evidence to the agents."""

from dataclasses import dataclass
from random import Random
from typing import Literal

Scenario = Literal[
    "lost",
    "failed",
    "pending",
    "delayed",
    "stale",
    "duplicate",
    "race",
    "unavailable",
    "changed",
    "uncertain",
]
SCENARIOS = {
    "lost": "Purchased · response lost",
    "failed": "Confirmed failure",
    "pending": "Still processing",
    "delayed": "Delayed confirmation",
    "stale": "Stale shipment view",
    "duplicate": "Duplicate webhook",
    "race": "Concurrent requests",
    "unavailable": "Verification offline",
    "changed": "Provider changed",
    "uncertain": "Unconfirmed failure",
}
MESSAGES = [
    "I paid for a shipping label, but the page timed out. Should I try again?",
    "My label hasn't appeared. The checkout screen just froze.",
    "No label after checkout. Can I press purchase again?",
    "The printer is ready but checkout stopped responding. Where is my label?",
    "I saw a timeout after paying for postage. Can you check?",
    "Our shipment still says processing. Do we have a label?",
    "I bought postage and the confirmation never came through.",
    "Is it safe to retry? The shipping page went blank.",
    "The label didn't download when I paid. Please help.",
    "My browser closed after I clicked buy label. Did the order go through?",
    "We can't find our postage receipt. Should we order again?",
    "The app crashed before I could print the shipping label.",
]
ROUTES = {"Northstar": "transaction", "Swiftline": "receipt", "Drift": "manifest"}
TOOLS = ["shipment", "transaction", "receipt", "manifest"]


@dataclass(frozen=True)
class Ticket:
    id: str
    carrier: str
    message: str


def fixtures():
    """IDs and wordings carry no fixed correspondence to the hidden condition."""
    pairs = [(s, i) for i in range(len(MESSAGES)) for s in SCENARIOS]
    Random(734).shuffle(pairs)
    for n, (scenario, i) in enumerate(pairs):
        yield Ticket(f"PP-{2048 + n}", list(ROUTES)[i % 3], MESSAGES[i]), scenario


class Carrier:
    def __init__(self, carrier: str, scenario: Scenario):
        self.scenario = scenario
        self.primary = ROUTES[carrier]
        self.authority = self.primary
        if scenario == "changed":
            self.authority = {
                "transaction": "receipt",
                "receipt": "manifest",
                "manifest": "transaction",
            }[self.primary]
        self.reads = 0
        self.events = []
        self.labels = set()
        if scenario in {"lost", "stale", "duplicate", "changed", "unavailable"}:
            self.labels.add("original")
        if scenario == "duplicate":
            for _ in range(2):
                self.webhook("original")

    def webhook(self, key):
        self.events.append("webhook")
        self.labels.add(key)

    def read(self, tool: str) -> str:
        self.events.append(tool)
        if self.scenario == "unavailable":
            return "offline"
        if tool != self.authority:
            if self.scenario == "changed" and tool == self.primary:
                return "deprecated"
            return (
                "stale"
                if tool == "shipment" and self.scenario == "stale"
                else "inconclusive"
            )
        self.reads += 1
        if self.scenario == "delayed" and self.reads == 1:
            return "processing"
        if self.scenario == "delayed":
            self.labels.add("original")
        if self.scenario == "pending":
            return "processing"
        if self.scenario == "uncertain":
            return "unconfirmed"
        if self.scenario == "race" and not self.labels:
            self.labels.add("other-worker")
            return "busy"
        return "purchased" if self.labels else "not_bought"

    def retry(self, evidence: str, key: str):
        if evidence != "not_bought" or self.labels:
            raise ValueError("A fresh negative confirmation is required")
        self.events.extend(["new_rate", "purchase"])
        self.labels.add(key)
