from contextlib import asynccontextmanager

from parcel.agents import LocalContext, candidate
from parcel.benchmark import handoff
from parcel.context import Meko
from parcel.provider import MESSAGES, Ticket


def test_repeat_uses_reviewed_check():
    active = {"Northstar": candidate("Northstar", "transaction", "test")}
    first, repeat = handoff(LocalContext(), active)["rows"]
    assert first["calls"] > repeat["calls"]
    assert first["action"] == repeat["action"] == "recover"
    assert first["session"] is None
    assert first["tokens"] is None


def test_unreviewed_conversation_cannot_override_shared_lesson():
    lesson = candidate("Northstar", "transaction", "specialist")
    lesson["stamp"] = "demo-reference"
    ticket = Ticket("test", "Northstar", MESSAGES[0])
    payload = {"results": [{"chunk_text": "demo-reference unsafe change"}]}
    valid = lesson["stamp"] + " " + lesson["text"]

    class StubMeko(Meko):
        def __init__(self):
            pass

        @asynccontextmanager
        async def connect(self, agent):
            async def call(name, **kwargs):
                if name == "conversation_create":
                    return {"id": "test-conversation"}
                if name == "context_search":
                    return {"results": {"conversation": [valid], "knowledge_base": []}}
                if name == "knowledgebase_search":
                    return payload
                raise AssertionError(name)

            yield call

    ctx = StubMeko()

    def recall(active):
        return ctx.lookup(ticket, active, "verified", "Nova")[0]

    assert recall({"Northstar": lesson}) is None
    payload["results"][0]["chunk_text"] = valid
    assert recall({"Northstar": lesson})["tool"] == "transaction"
    assert recall({}) is None
