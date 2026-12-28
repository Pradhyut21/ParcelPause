"""Optional remote context and model providers. No implicit failover on a remote error."""

import asyncio
import base64
import json
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx

from .agents import LocalContext
from .provider import TOOLS


def find_value(obj, keys):
    if isinstance(obj, list):
        for val in obj:
            result = find_value(val, keys)
            if result:
                return result
    if isinstance(obj, dict):
        for key in keys:
            if obj.get(key):
                return obj[key]
        for val in obj.values():
            result = find_value(val, keys)
            if result:
                return result
    return None


class Meko(LocalContext):
    name = "Meko Cloud"

    def __init__(self):
        self.key = os.environ["MEKO_API_KEY"]
        self.pack = os.environ["MEKO_DATAPACK_ID"]
        self.url = os.getenv("MEKO_URL") or "https://mcp.mekodata.ai/mcp"

    @asynccontextmanager
    async def connect(self, agent):
        import jsonschema
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        key = (
            (os.getenv("MEKO_READER_KEY") or self.key) if agent == "Nova" else self.key
        )
        async with streamablehttp_client(
            self.url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=20,
            sse_read_timeout=45,
        ) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                schemas = {
                    t.name: t.inputSchema for t in (await session.list_tools()).tools
                }

                async def call(name, **kwargs):
                    schema = schemas[name]
                    fields = schema["properties"]
                    args = {"datapack_id": self.pack, "agent_id": agent, **kwargs}
                    args = {k: v for k, v in args.items() if k in fields}
                    if "metadata" in args and isinstance(args["metadata"], dict):
                        types = fields["metadata"].get("anyOf", [fields["metadata"]])
                        if any(field.get("type") == "string" for field in types):
                            args["metadata"] = json.dumps(args["metadata"])
                    jsonschema.validate(args, schema)
                    reply = await session.call_tool(name, args)
                    if reply.isError:
                        raise RuntimeError(f"Meko rejected {name}")
                    payload = reply.structuredContent
                    if not payload:
                        raw = next(c.text for c in reply.content if c.type == "text")
                        payload = json.loads(raw)
                    if isinstance(payload, dict) and payload.get("error"):
                        raise RuntimeError(f"Meko {name}: {payload['error']}")
                    return payload

                yield call

    async def start(self, call, key):
        result = await call(
            "conversation_create", session_id=key, title=f"ParcelPause {key}"
        )
        cid = find_value(result, ["conversation_id", "id"])
        if not cid:
            raise ValueError("Missing conversation ID")
        return cid

    async def search(self, ticket, lesson, agent):
        async with self.connect(agent) as call:
            cid = await self.start(call, uuid4().hex)
            query = f"{ticket.carrier} label checkout timeout. {ticket.message}"
            result = await call(
                "context_search", query=query, conversation_id=cid, limit=5
            )
            # Only shared knowledge can authorize use of a reviewed shortcut.
            kb = (
                find_value(result, ["knowledge_base", "knowledgebase", "knowledge"])
                or {}
            )
            if lesson and lesson["stamp"] not in json.dumps(kb):
                kb = await call(
                    "knowledgebase_search", query=query, limit=5, conversation_id=cid
                )
            # Only use the text read back from the shared layer. The local index
            # pins both the approved revision and its content for revocation.
            hit = None
            if lesson:
                chunks = kb.get("results", []) if isinstance(kb, dict) else kb
                for row in chunks or []:
                    if not isinstance(row, dict):
                        continue
                    text = (
                        row.get("chunk_text")
                        or row.get("text")
                        or row.get("memory")
                        or ""
                    )
                    expected = lesson["stamp"] + " " + lesson["text"]
                    if expected in text:
                        content = text.split(lesson["stamp"] + " ", 1)[1]
                        check = content.split("check the ", 1)[1].split()[0]
                        if check in TOOLS and check == lesson["tool"]:
                            hit = {
                                **lesson,
                                "tool": check,
                                "text": content[: len(lesson["text"])],
                            }
                            break
            return hit, {
                "session": cid,
                "sources": [hit["stamp"]] if hit else [],
                "detail": "Shared lesson retrieved."
                if hit
                else "No verified shared match.",
            }

    def lookup(self, ticket, active, mode, agent):
        if mode in ("none", "basic"):
            return super().lookup(ticket, active, mode, agent)
        return asyncio.run(self.search(ticket, active.get(ticket.carrier), agent))

    async def save(self, run):
        async with self.connect(run["agent"]) as call:
            data = dict(conversation_id=run["session"])
            result = await call(
                "conversation_add_message",
                **data,
                input=run["ticket"]["message"],
                output=run["message"],
                seed=run["id"],
                plan=[
                    "Search shared context",
                    "Check carrier evidence",
                    "Select a safe resolution",
                ],
                metadata={
                    "decision": run["id"],
                    "evidence": run["evidence"],
                    "lesson": run["lesson"] or "none",
                    "trace": run["trace"],
                },
            )
            if run["tokens"] is not None:
                await call(
                    "track_token_usage",
                    **data,
                    name="parcelpause",
                    message_id=find_value(result, ["message_id", "id"]),
                    model=os.environ.get("LLM_MODEL", "gpt-4.1-mini"),
                    input_tokens=run["input_tokens"],
                    output_tokens=run["output_tokens"],
                    total_tokens=run["tokens"],
                )

    def record(self, run):
        if run.get("session"):
            asyncio.run(self.save(run))

    async def publish(self, lesson, tests, checkpoint):
        async with self.connect("Reviewer") as call:
            cid = await self.start(call, lesson["stamp"])
            if not lesson.get("memory"):
                # Recover a previous write if a connection was lost before its response.
                existing = await call(
                    "memory_search", query=lesson["stamp"], conversation_id=cid, limit=5
                )
                items = find_value(existing, ["results", "memories"]) or []
                match = next(
                    (row for row in items if lesson["stamp"] in json.dumps(row)), None
                )
                if not match:
                    match = await call(
                        "memory_add",
                        text=lesson["stamp"] + " " + lesson["text"],
                        conversation_id=cid,
                        metadata={"lesson": lesson["id"]},
                    )
                lesson["memory"] = find_value(match, ["memory_id", "id"])
                if not lesson["memory"]:
                    raise ValueError("Meko returned no memory ID")
                checkpoint(lesson)
            report = json.dumps({"lesson": lesson["text"], "tests": tests}).encode()
            await call(
                "artifact_put",
                conversation_id=cid,
                content_type="application/json",
                filename=lesson["stamp"] + ".json",
                content_base64=base64.b64encode(report).decode(),
            )
            existing = await call(
                "knowledgebase_search", conversation_id=cid, query=lesson["stamp"]
            )
            if lesson["stamp"] not in json.dumps(existing):
                await call(
                    "memory_promote", conversation_id=cid, memory_ids=[lesson["memory"]]
                )
        async with self.connect("Nova") as call:
            cid = await self.start(call, uuid4().hex)
            for wait in (0, 1, 2, 4, 8):
                await asyncio.sleep(wait)
                kb = await call(
                    "knowledgebase_search", query=lesson["stamp"], conversation_id=cid
                )
                if lesson["stamp"] in json.dumps(kb):
                    return
            raise RuntimeError("Shared knowledge is not yet visible")


class Planner:
    """Select a first read using the same model and tool set in each condition."""

    def __init__(self, context):
        self.context = context
        self.name = context.name

    def lookup(self, ticket, active, mode, agent):
        hit, stats = self.context.lookup(ticket, active, mode, agent)
        guidance = hit["text"] if hit else stats["detail"]
        prompt = (
            f"Choose a first read to resolve a shipping support ticket. Valid tools: {TOOLS}. "
            f"Return JSON with a single key tool. Ticket: {ticket.carrier} {ticket.message}. "
            f"Available guidance: {guidance}"
        )
        base = os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        response = httpx.post(
            base.rstrip("/") + "/chat/completions",
            timeout=30,
            headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]},
            json={
                "model": os.getenv("LLM_MODEL") or "gpt-4.1-mini",
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        response.raise_for_status()
        result = response.json()
        choice = json.loads(result["choices"][0]["message"]["content"])["tool"]
        if choice not in TOOLS:
            raise ValueError("Unsupported read")
        usage = result["usage"]
        stats.update(
            suggestion=choice,
            tokens=usage["total_tokens"],
            input_tokens=usage["prompt_tokens"],
            output_tokens=usage["completion_tokens"],
        )
        stats["detail"] += f" Model selected {choice}."
        return hit, stats

    def record(self, run):
        self.context.record(run)


def configured():
    if bool(os.getenv("MEKO_API_KEY")) != bool(os.getenv("MEKO_DATAPACK_ID")):
        raise RuntimeError("Set both MEKO_API_KEY and MEKO_DATAPACK_ID.")
    remote = Meko() if os.getenv("MEKO_API_KEY") else LocalContext()
    return Planner(remote) if os.getenv("LLM_API_KEY") else remote
