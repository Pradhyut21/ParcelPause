from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from app import create_app
from parcel.agents import LocalContext, solve
from parcel.benchmark import EXPECTED
from parcel.provider import ROUTES, SCENARIOS, Carrier, Ticket, fixtures
from parcel.store import Store


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Store(tmp_path / "demo.db"), LocalContext())) as app:
        yield app


def test_all_fixtures_are_resolved_by_evidence():
    batch = list(fixtures())
    assert len({t.id for t, _ in batch}) == 120
    for ticket, condition in batch:
        result = solve(ticket, Carrier(ticket.carrier, condition), {}, LocalContext())
        assert result["action"] == EXPECTED[condition]
        assert result["labels"] <= 1


@given(
    st.sampled_from(list(SCENARIOS)), st.sampled_from(list(ROUTES)), st.integers(0, 4)
)
def test_webhooks_and_repeated_reads(condition, carrier, repeats):
    sim = Carrier(carrier, condition)
    if sim.labels:
        for _ in range(repeats):
            sim.webhook("original")
    for _ in range(2):
        solve(Ticket("test", carrier, "timeout"), sim, {}, LocalContext())
    assert len(sim.labels) <= 1


def test_race_is_idempotent(client):
    k = client.get("/api/state").json()["inbox"][0]["id"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        runs = list(pool.map(lambda _: client.post("/api/inbox/" + k).json(), range(8)))
    assert len(set(r["id"] for r in runs)) == 1


def test_twin_replay(client):
    request = dict(left="lost", right="failed", request_id=uuid4().hex)
    a = client.post("/api/twins", json=request).json()
    b = client.post("/api/twins", json=request).json()
    assert a == b
    assert [r["action"] for r in a["runs"]] == ["recover", "retry"]
    assert a["runs"][0]["lesson"] == a["runs"][1]["lesson"]
    request["left"] = "pending"
    assert client.post("/api/twins", json=request).status_code == 409


def test_retire_verify_and_reteach(client):
    client.post("/api/twins", json={"left": "pending", "right": "unavailable"})
    assert client.post("/api/lessons/northstar-v1/retire").is_success
    queue = client.get("/api/state").json()["reviews"]
    assert sorted(q["state"] for q in queue) == ["open", "open", "verified", "verified"]
    item = next(q for q in queue if q["state"] == "open")
    assert client.post("/api/reviews/" + item["id"] + "/close").is_success
    assert not client.post("/api/twins", json={}).json()["runs"][0]["lesson"]
    for i, tool in enumerate(["shipment", "transaction"], 2):
        assert client.post(
            "/api/lessons", json={"carrier": "Northstar", "tool": tool}
        ).is_success
        path = f"/api/lessons/northstar-v{i}/"
        status = client.post(path + "approve").status_code
        if tool == "shipment":
            assert status == 409
            assert client.post(path + "reject").is_success
        else:
            assert status == 200
    assert (
        client.post("/api/twins", json={}).json()["runs"][1]["lesson"] == "northstar-v3"
    )


def test_four_way_comparison(client):
    report = client.post("/api/benchmark").json()
    assert set(report["metrics"]) == {"none", "basic", "shared", "verified"}
    for row in report["metrics"].values():
        assert row["n"] == row["correct"] == 120
        assert row["duplicates"] == 0 and row["tokens"] is None
    assert report["metrics"]["shared"]["calls"] < report["metrics"]["none"]["calls"]
    curve = report["coverage"]
    assert curve[-1]["calls"] < curve[0]["calls"]
    assert all(point["correct"] == point["n"] for point in curve)
    assert [item["state"] for item in client.get("/api/state").json()["library"]] == [
        "active",
        "pending",
    ]


def test_state_survives_restart(tmp_path):
    store = Store(tmp_path / "state.db")
    with TestClient(create_app(store, LocalContext())) as client:
        run = client.post("/api/twins", json={}).json()
    with TestClient(create_app(store, LocalContext())) as client:
        assert client.get("/api/state").json()["pair"]["id"] == run["id"]
