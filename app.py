"""ParcelPause local workbench. Network actions occur only for configured integrations."""

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parcel.agents import LocalContext, candidate, lesson_tests, now, solve
from parcel.benchmark import benchmark, coverage_study, handoff
from parcel.context import Meko, Planner, configured
from parcel.provider import (
    MESSAGES,
    ROUTES,
    SCENARIOS,
    TOOLS,
    Carrier,
    Scenario,
    Ticket,
    fixtures,
)
from parcel.store import Store

load_dotenv()
tickets = {t.id: (t, s) for t, s in fixtures()}
lock = Lock()


class TwinRequest(BaseModel):
    left: Scenario = "lost"
    right: Scenario = "failed"
    request_id: str = Field(
        default_factory=lambda: uuid4().hex, pattern="^[a-zA-Z0-9-]{8,60}$"
    )


class TeachRequest(BaseModel):
    carrier: str
    tool: str
    source: str = "Specialist review"


def lessons(data):
    return {
        item["carrier"]: item
        for item in data.all("lessons")
        if item["state"] == "active"
    }


def draft(data, carrier, tool, source):
    library = [x for x in data.all("lessons") if x["carrier"] == carrier]
    if any(x["state"] == "pending" for x in library):
        raise HTTPException(409, "Review the existing proposal for this carrier first.")
    item = candidate(carrier, tool, source, len(library) + 1)
    item.update(stamp="PP-" + uuid4().hex[:16], tests=lesson_tests(item))
    data.put("lessons", item["id"], item)
    return item


def create_app(store=None, context=None):
    db = store or Store()
    ctx = context or configured()
    provider = ctx.context if isinstance(ctx, Planner) else ctx
    live = isinstance(provider, Meko)

    def execute(ticket, scenario, agent, active):
        run = solve(ticket, Carrier(ticket.carrier, scenario), active, ctx, agent=agent)
        ctx.record(run)
        return run

    def commit(data, runs):
        available = {lesson["id"] for lesson in lessons(data).values()}
        for run in runs:
            if run["lesson"] and run["lesson"] not in available:
                raise HTTPException(
                    409, "The lesson changed during review. Run the case again."
                )
            data.put("decisions", run["id"], run)
            data.put(
                "ledger",
                run["ticket"]["id"],
                dict(
                    labels=run["labels"],
                    action=run["action"],
                    evidence=run["evidence"],
                    decision=run["id"],
                ),
            )

    def compare(pair):
        with lock:
            with db.transaction() as data:
                cached = data.get("pairs", pair.request_id)
                if cached:
                    if cached["choices"] != [pair.left, pair.right]:
                        raise HTTPException(
                            409, "Use a new request ID for different cases."
                        )
                    return cached
                active = lessons(data)
            with ThreadPoolExecutor(max_workers=2) as pool:
                jobs = [
                    pool.submit(
                        execute,
                        Ticket(
                            f"T-{pair.request_id}-{letter}", "Northstar", MESSAGES[0]
                        ),
                        scenario,
                        agent,
                        active,
                    )
                    for letter, scenario, agent in [
                        ("A", pair.left, "Atlas"),
                        ("B", pair.right, "Nova"),
                    ]
                ]
                runs = [job.result() for job in jobs]
            result = dict(
                id=pair.request_id,
                created=now(),
                runs=runs,
                choices=[pair.left, pair.right],
            )
            with db.transaction(write=True) as data:
                existing = data.get("pairs", pair.request_id)
                if existing:
                    return existing
                commit(data, runs)
                data.put("pairs", pair.request_id, result)
                data.put("control", "latest", {"key": pair.request_id})
            return result

    @asynccontextmanager
    async def lifespan(app):
        with db.transaction(write=True) as data:
            meta = data.get("control", "setup")
            target = provider.pack if live else "local"
            if meta and meta["target"] != target:
                raise RuntimeError(
                    "Choose a fresh ParcelPause database for this datapack."
                )
            if not meta:
                data.put("control", "setup", {"target": target})
                seed = draft(
                    data, "Northstar", "transaction", "Sample specialist review"
                )
                if not live:
                    seed.update(state="active", approved=now())
                    data.put("lessons", seed["id"], seed)
                draft(data, "Swiftline", "receipt", "Sample specialist review")
        if not live and not isinstance(ctx, Planner):
            compare(TwinRequest(request_id="sample01"))
        yield

    api = FastAPI(title="ParcelPause", lifespan=lifespan)

    @api.middleware("http")
    async def browser_writes(request: Request, call_next):
        if (
            request.method == "POST"
            and request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse(
                {"detail": "Cross-site requests are disabled."}, status_code=403
            )
        return await call_next(request)

    @api.exception_handler(Exception)
    async def connection_error(request, exc):
        return JSONResponse(
            {
                "detail": "Operation failed. Check the database, credentials and connection, then retry.",
                "type": type(exc).__name__,
            },
            status_code=502,
        )

    @api.get("/api/state")
    def state():
        with db.transaction() as data:
            latest = data.get("control", "latest")
            pair = data.get("pairs", latest["key"]) if latest else None
            library = data.all("lessons")
            history = sorted(
                data.all("decisions"), key=lambda r: r["created"], reverse=True
            )
            done = {r["ticket"]["id"]: r["id"] for r in history}
            return dict(
                pair=pair,
                library=library,
                history=history,
                reviews=data.all("reviews"),
                scenarios=SCENARIOS,
                tools=TOOLS,
                carriers=list(ROUTES),
                context=ctx.name,
                model=os.getenv("LLM_MODEL") or "gpt-4.1-mini"
                if isinstance(ctx, Planner)
                else "Rules",
                database="Postgres" if db.url else "SQLite",
                inbox=[
                    {**asdict(t), "run": done.get(t.id)} for t, _ in tickets.values()
                ],
                handoff=data.get("control", "handoff"),
                benchmark=data.get("control", "bench"),
            )

    @api.post("/api/twins")
    def twins(pair: TwinRequest):
        return compare(pair)

    @api.post("/api/inbox/{key}")
    def resolve(key: str):
        if key not in tickets:
            raise HTTPException(404, "Ticket not found")
        with lock:
            with db.transaction() as data:
                prior = data.get("ledger", key)
                if prior:
                    return data.get("decisions", prior["decision"])
                active = lessons(data)
            ticket, scenario = tickets[key]
            run = execute(ticket, scenario, "Nova", active)
            with db.transaction(write=True) as data:
                prior = data.get("ledger", key)
                if prior:
                    return data.get("decisions", prior["decision"])
                commit(data, [run])
                if (
                    run["tool"]
                    and not run["lesson"]
                    and run["action"] in ("retry", "recover")
                ):
                    if not any(
                        x["carrier"] == ticket.carrier and x["state"] != "retired"
                        for x in data.all("lessons")
                    ):
                        draft(data, ticket.carrier, run["tool"], ticket.id)
            return run

    @api.post("/api/lessons")
    def teach(body: TeachRequest):
        if body.carrier not in ROUTES or body.tool not in TOOLS:
            raise HTTPException(422, "Unknown carrier or check.")
        with db.transaction(write=True) as data:
            return draft(data, body.carrier, body.tool, body.source[:70])

    def checkpoint(item):
        with db.transaction(write=True) as data:
            data.put("lessons", item["id"], item)

    @api.post("/api/lessons/{key}/{operation}")
    def review(key: str, operation: str):
        with lock:
            with db.transaction() as data:
                item = data.get("lessons", key)
            if not item:
                raise HTTPException(404, "Lesson not found")
            if operation == "approve" and item["state"] == "pending":
                if not all(t["passed"] for t in lesson_tests(item)):
                    raise HTTPException(
                        409, "The proposed check failed the scenario tests."
                    )
                if live:
                    asyncio.run(provider.publish(item, item["tests"], checkpoint))
                item.update(state="active", approved=now())
            elif operation == "retire" and item["state"] == "active":
                item.update(state="retired", retired=now())
            elif operation == "reject" and item["state"] == "pending":
                item["state"] = "rejected"
            else:
                raise HTTPException(
                    409, "Lesson state has changed. Refresh and try again."
                )
            with db.transaction(write=True) as data:
                old = lessons(data).get(item["carrier"])
                if old and item["state"] in ("active", "retired"):
                    old.update(state="retired", retired=now())
                    data.put("lessons", old["id"], old)
                    for run in data.all("decisions"):
                        if run["lesson"] != old["id"]:
                            continue
                        # The recorded outcome is immutable. Re-evaluate only the need for follow-up.
                        entry = data.get("ledger", run["ticket"]["id"])
                        settled = entry["labels"] == 1 and entry["action"] in (
                            "recover",
                            "retry",
                        )
                        data.put(
                            "reviews",
                            run["id"],
                            dict(
                                id=run["id"],
                                lesson=old["id"],
                                ticket=run["ticket"]["id"],
                                state="verified" if settled else "open",
                                reason="One label confirmed"
                                if settled
                                else "Transaction unresolved",
                            ),
                        )
                data.put("lessons", key, item)
            return item

    @api.post("/api/reviews/{key}/close")
    def close(key: str):
        with db.transaction(write=True) as data:
            item = data.get("reviews", key)
            if not item or item["state"] != "open":
                raise HTTPException(409, "No pending review.")
            item.update(state="reviewed", reviewed=now())
            data.put("reviews", key, item)
            return item

    @api.post("/api/handoff")
    def transfer():
        with lock:
            with db.transaction() as data:
                active = lessons(data)
            if "Northstar" not in active:
                raise HTTPException(
                    409, "Approve a Northstar lesson before testing recall."
                )
            result = handoff(ctx, active)
            with db.transaction(write=True) as data:
                data.put("control", "handoff", result)
            return result

    @api.post("/api/benchmark")
    def evaluate():
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "Another investigation is already running.")
        try:
            with db.transaction() as data:
                active = lessons(data)
            report = dict(
                metrics=benchmark(LocalContext(), active),
                coverage=coverage_study(),
                created=now(),
                context="Local simulation",
                versions=[x["id"] for x in active.values()],
            )
            with db.transaction(write=True) as data:
                data.put("control", "bench", report)
            return report
        finally:
            lock.release()

    if Path("web/out/index.html").exists():
        api.mount("/", StaticFiles(directory="web/out", html=True), name="console")
    return api
