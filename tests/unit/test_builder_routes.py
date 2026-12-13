"""Builder API: validation, one run at a time, run listing (the job process is not started here)."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from cloud.api import builder_routes as R
from core.builder.presets import PRESETS


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("QUANTOS_HOME_DIR", str(tmp_path))
    started = []

    def fake_spawn(rid):
        b = R._busy()
        if b:
            raise R.HTTPException(409, "busy")
        (R.J.home() / "lock").write_text(rid, encoding="utf-8")
        started.append(rid)
    monkeypatch.setattr(R, "_spawn", fake_spawn)
    app = FastAPI()
    app.include_router(R.router)
    c = TestClient(app)
    c.started = started
    return c


def test_meta_lists_presets_and_trials(client):
    m = client.get("/lab/builder/meta").json()
    assert {p["id"] for p in m["presets"]} == {p["id"] for p in PRESETS}
    assert m["trials"]["base"] == 347 and m["trials"]["builder_rules"] == 0
    assert "supertrend" in m["indicator_types"] and "crosses_above" in m["ops"]


def test_every_preset_is_a_valid_rule():
    from core.builder.spec import parse
    for p in PRESETS:
        parse(p["spec"])


def test_bad_rule_is_rejected(client):
    r = client.post("/lab/builder/runs", json={"spec": {"underlying": "SENSEX"}})
    assert r.status_code == 422 and "rule not valid" in r.json()["detail"]
    assert client.post("/lab/builder/runs", json={}).status_code == 422


def test_one_run_at_a_time_and_listing(client):
    spec = PRESETS[0]["spec"]
    rid = client.post("/lab/builder/runs", json={"spec": spec}).json()["id"]
    assert client.started == [rid]
    r = client.post("/lab/builder/runs", json={"spec": spec})
    assert r.status_code == 409
    assert len(list((R.J.home() / "runs").iterdir())) == 1          # the refused run left nothing behind
    (R.J.run_dir(rid) / "status.json").write_text(json.dumps({"state": "done", "n_trades": 5}), encoding="utf-8")
    rid2 = client.post("/lab/builder/runs", json={"spec": spec | {"name": "again"}}).json()["id"]
    assert rid2 != rid
    runs = client.get("/lab/builder/runs").json()["runs"]
    assert {x["id"] for x in runs} == {rid, rid2}
    got = client.get(f"/lab/builder/runs/{rid}").json()
    assert got["status"]["state"] == "done" and got["result"] is None and got["spec"]["underlying"] == "NIFTY"
    assert client.get("/lab/builder/runs/nope").status_code == 404


def test_trial_count_counts_distinct_rules(tmp_path, monkeypatch):
    monkeypatch.setenv("QUANTOS_HOME_DIR", str(tmp_path))
    R.J.home().mkdir(parents=True)
    spec = PRESETS[0]["spec"]
    h = R.J.spec_hash(spec)
    assert R.J.spec_hash(spec | {"name": "renamed"}) == h              # renaming is not a new rule
    assert R.J.n_trials_for(h) == 348
    (R.J.home() / "trials.jsonl").write_text(json.dumps({"hash": h}) + "\n", encoding="utf-8")
    assert R.J.n_trials_for(h) == 348 and R.J.n_trials_for("other") == 349


def test_resume_fetch_or_skip(client):
    spec = PRESETS[0]["spec"]
    rid = client.post("/lab/builder/runs", json={"spec": spec}).json()["id"]
    d = R.J.run_dir(rid)
    (d / "status.json").write_text(json.dumps({"state": "needs_fetch", "missing": 1}), encoding="utf-8")
    assert client.post(f"/lab/builder/runs/{rid}/fetch?skip=true").status_code == 200
    assert json.loads((d / "request.json").read_text(encoding="utf-8")) == {"skip": True}
    assert json.loads((d / "status.json").read_text(encoding="utf-8"))["state"] == "queued"
    assert client.post(f"/lab/builder/runs/{rid}/fetch").status_code == 409     # still queued: one run at a time
    (d / "status.json").write_text(json.dumps({"state": "needs_fetch", "missing": 1}), encoding="utf-8")
    assert client.post(f"/lab/builder/runs/{rid}/fetch").status_code == 200
    assert json.loads((d / "request.json").read_text(encoding="utf-8")) == {"fetch": True}
    assert client.post("/lab/builder/runs/nope/fetch").status_code == 404
