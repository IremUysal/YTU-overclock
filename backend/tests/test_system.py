import pytest
from fastapi.testclient import TestClient

from app import loss
from app.config import ALERT_AFTER, TYPES, WINDOW
from app.db import Database
from app.efficiency import TypeModel
from app.engine import Engine, EngineError
from app.main import create_app

MODELS = {t: TypeModel(t) for t in TYPES}
CASE = dict(excess_kwh_h=5, energy_price=4, excess_scrap_h=6, part_cost=25,
            repair_h=0.75, parts_h=100, profit=8, restart_cost=24)


@pytest.fixture
def engine():
    e = Engine(Database(":memory:"), seed=42, models=MODELS)
    run(e, 30)
    return e


def run(e, n):
    for _ in range(n):
        e.tick()


def alert(e, machine, fault, severity=1.0):
    e.inject(machine, fault, severity)
    run(e, WINDOW + ALERT_AFTER)
    return e.machines[machine].alert


# --- kayıp hesabı ---
def test_six_hours_left_stopping_is_cheaper():
    r = loss.compare(**CASE, hours_left=6)
    assert (r["cont"]["total"], r["stop"]["total"], r["cheaper"]) == (1020, 624, "stop")


def test_two_hours_left_continuing_is_cheaper():
    r = loss.compare(**CASE, hours_left=2)
    assert (r["cont"]["total"], r["stop"]["total"], r["cheaper"]) == (340, 624, "continue")


def test_failure_risk_is_added():
    r = loss.compare(**CASE, hours_left=2, failure_prob=0.1, failure_cost=6000)
    assert r["cont"]["total"] == 940 and r["cheaper"] == "stop"


# --- verimlilik ve uyarı ---
def test_normal_production_is_optimal():
    e = Engine(Database(":memory:"), seed=1, models=MODELS)
    run(e, 235)
    assert all(e.status(m) == "optimal" for m in e.machines.values())
    assert e.report()["summary"]["total"] == 0


def test_short_spike_does_not_alert(engine):
    engine.inject("apre-1", "air_leak")
    run(engine, 4)
    engine.machines["apre-1"].sim.clear()
    run(engine, 40)
    assert engine.machines["apre-1"].alert is None


@pytest.mark.parametrize("machine", ["apre-1", "enjeksiyon-1", "konveyor-1"])
@pytest.mark.parametrize("fault", ["air_leak", "worn_tool", "idle"])
def test_cause_is_found(engine, machine, fault):
    assert alert(engine, machine, fault)["cause"] == fault


def test_unfamiliar_problem_is_not_guessed(engine):
    a = alert(engine, "apre-1", "overheat")
    assert a["cause"] == "unknown" and a["recommendation"] is None
    with pytest.raises(EngineError):
        engine.decide(a["id"], "stop", "İrem", make_rule=True)
    engine.decide(a["id"], "stop", "İrem")


def test_recommendation_depends_on_problem(engine):
    assert alert(engine, "apre-1", "worn_tool")["recommendation"] == "stop"
    assert alert(engine, "apre-2", "air_leak")["recommendation"] == "continue"


# --- karar ---
def test_stop_repairs_and_returns_to_production(engine):
    a = alert(engine, "apre-1", "worn_tool")
    before = engine.db.repair_estimate("finishing", "worn_tool")["count"]
    engine.decide(a["id"], "stop", "İrem")
    assert engine.machines["apre-1"].sim.state == "stopped"
    run(engine, 60)
    assert engine.status(engine.machines["apre-1"]) == "optimal"
    assert engine.db.repair_estimate("finishing", "worn_tool")["count"] == before + 1


def test_hold_does_not_hide_a_real_fault(engine):
    a = alert(engine, "apre-1", "worn_tool")
    engine.decide(a["id"], "hold", "İrem")
    run(engine, 80)
    assert engine.machines["apre-1"].sim.state == "standby"
    engine.resolve(a["id"], "İrem")
    assert engine.machines["apre-1"].sim.state == "running"


def test_continue_asks_again_when_loss_grows(engine):
    a = alert(engine, "apre-1", "worn_tool", 0.7)
    engine.decide(a["id"], "continue", "İrem")
    engine.machines["apre-1"].sim.severity = 3
    run(engine, 60)
    assert engine.machines["apre-1"].alert["status"] == "pending"


# --- kurallar ---
def test_rule_applies_to_same_type_only(engine):
    a = alert(engine, "apre-1", "worn_tool")
    engine.decide(a["id"], "stop", "İrem", make_rule=True)
    other = alert(engine, "apre-2", "worn_tool")
    assert other["status"] == "active" and other["action"] == "stop"
    assert other["decided_by"].startswith("Kural #")
    assert alert(engine, "konveyor-1", "worn_tool")["status"] == "pending"


def test_disabled_and_changed_rule(engine):
    a = alert(engine, "apre-1", "air_leak")
    engine.decide(a["id"], "continue", "İrem", make_rule=True)
    rule = engine.rules()[0]
    engine.update_rule(rule["id"], "İrem", active=False)
    b = alert(engine, "apre-2", "air_leak")
    assert b["status"] == "pending"
    engine.decide(b["id"], "stop", "İrem")
    run(engine, 60)
    engine.update_rule(rule["id"], "İrem", action="stop", active=True)
    assert alert(engine, "apre-2", "air_leak")["action"] == "stop"


def test_rule_asks_again_when_problem_is_worse(engine):
    a = alert(engine, "apre-1", "air_leak", 0.8)
    engine.decide(a["id"], "continue", "İrem", make_rule=True)
    worse = alert(engine, "apre-2", "air_leak", 1.8)
    assert worse["status"] == "pending" and "Yeniden karar" in worse["note"]


# --- API ---
def test_api_flow(monkeypatch):
    monkeypatch.setenv("DEVICE_KEY", "test-anahtari")
    e = Engine(Database(":memory:"), seed=42, models=MODELS)
    with TestClient(create_app(run_loop=False, engine=e)) as c:
        run(e, 30)
        assert c.post("/api/simulation/fault", json=dict(machine_id="apre-1", fault="worn_tool")).status_code == 200
        assert c.post("/api/simulation/fault", json=dict(machine_id="apre-1", fault="idle")).status_code == 409
        run(e, 24)
        a = c.get("/api/state").json()["machines"][0]["alert"]
        url = f"/api/alerts/{a['id']}/decision"
        assert c.post(url, json=dict(action="patlat", by="İrem")).status_code == 422
        assert c.post(url, json=dict(action="stop", by="İrem", make_rule=True)).status_code == 200
        assert c.post(url, json=dict(action="stop", by="İrem")).status_code == 409
        assert c.get("/api/rules").json()[0]["action"] == "stop"
        assert c.get("/api/report").json()["summary"]["avoided"] > 0
        with c.websocket_connect("/ws") as ws:
            assert len(ws.receive_json()["machines"]) == 4


def test_device_reading_needs_key_and_never_gets_commands(monkeypatch):
    monkeypatch.setenv("DEVICE_KEY", "test-anahtari")
    e = Engine(Database(":memory:"), seed=42, models=MODELS)
    body = dict(power_kw=32, air_m3h=9, temp_c=165, vibration_mms=1, parts=0, scrap=0, interval_min=2)
    with TestClient(create_app(run_loop=False, engine=e)) as c:
        url = "/api/machines/apre-1/readings"
        assert c.post(url, json=body).status_code == 401
        for _ in range(30):
            assert c.post(url, json=body, headers={"X-Device-Key": "test-anahtari"}).status_code == 202
        m = e.machines["apre-1"]
        assert m.alert["cause"] == "idle"
        e.decide(m.alert["id"], "hold", "İrem")
        assert m.sim.state == "running" and "elle" in m.alert["note"]


def test_machine_name_survives_price_change_and_restart():
    db = Database(":memory:")
    e = Engine(db, seed=42, models=MODELS)
    with TestClient(create_app(run_loop=False, engine=e)) as c:
        assert c.patch("/api/machines/apre-1", json=dict(name="Büyük apre")).status_code == 200
        assert c.patch("/api/machines/apre-1", json=dict(name="   ")).status_code == 409
        prices = c.get("/api/settings").json()
        assert c.put("/api/settings", json=prices).status_code == 200
    assert Engine(db, seed=1, models=MODELS).machines["apre-1"].info["name"] == "Büyük apre"


def test_hold_is_recommended_when_machine_waits(engine):
    assert alert(engine, "apre-1", "idle")["recommendation"] == "hold"


def test_settings_from_older_version_are_completed():
    db = Database(":memory:")
    old = db.settings()
    del old["types"]["conveyor"]["wake_cost"]
    db.save_settings(old)
    assert db.settings()["types"]["conveyor"]["wake_cost"] == 1.0


def test_restart_clears_history_but_keeps_names_and_prices(engine):
    engine.rename("apre-1", "Büyük apre")
    a = alert(engine, "apre-1", "worn_tool")
    engine.decide(a["id"], "stop", "İrem", make_rule=True)
    run(engine, 60)
    engine.restart()
    report = engine.report()
    assert report["summary"]["total"] == 0 and report["summary"]["avoided"] == 0
    assert report["events"] == [] and engine.rules() == []
    assert engine.db.repair_estimate("finishing", "worn_tool")["count"] == 40
    assert engine.machines["apre-1"].info["name"] == "Büyük apre"
    run(engine, 30)
    assert alert(engine, "apre-1", "worn_tool")["status"] == "pending"


def test_units_and_names_follow_the_machine(engine):
    a = alert(engine, "apre-1", "worn_tool")
    assert a["cause_label"] == "Aşınmış silindir"
    assert "metre" in a["loss"]["stop"]["items"][0]["formula"]
    assert any(s["label"] == "Metre başına enerji" for s in a["signals"])
    b = alert(engine, "enjeksiyon-1", "worn_tool")
    assert b["cause_label"] == "Aşınmış kalıp" and "parça" in b["loss"]["stop"]["items"][0]["formula"]


def test_rules_of_removed_machine_types_are_dropped(tmp_path):
    path = str(tmp_path / "old.db")
    db = Database(path)
    db.run("INSERT INTO rules VALUES(1,'hydraulic_press','worn_tool','stop',1,1000,'İrem','2026')")
    e = Engine(Database(path), seed=1, models=MODELS)
    assert e.rules() == []
