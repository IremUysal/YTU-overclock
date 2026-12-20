import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import FAULTS, FEATURES, TICK_SECONDS, TYPES
from .db import Database
from .engine import Engine, EngineError

ROOT = Path(__file__).resolve().parents[2]
log = logging.getLogger("retrofit")
Action = Literal["continue", "stop", "hold"]
Name = Field(min_length=1, max_length=40)


class Reading(BaseModel):
    power_kw: float = Field(ge=0, le=10000)
    air_m3h: float = Field(0, ge=0, le=100000)
    temp_c: float = Field(ge=-50, le=2000)
    vibration_mms: float = Field(0, ge=0, le=1000)
    parts: int = Field(ge=0, le=100000)
    scrap: int = Field(0, ge=0, le=100000)
    interval_min: float = Field(gt=0, le=60)


class Decision(BaseModel):
    action: Action
    by: str = Name
    make_rule: bool = False


class By(BaseModel):
    by: str = Name


class MachineName(BaseModel):
    name: str = Name


class RuleUpdate(By):
    action: Optional[Action] = None
    active: Optional[bool] = None


class Fault(BaseModel):
    machine_id: str
    fault: Literal["air_leak", "worn_tool", "idle", "overheat"]
    severity: float = Field(1.0, ge=0.5, le=3)


class SimControl(BaseModel):
    paused: Optional[bool] = None
    planned_hours: Optional[float] = Field(None, ge=0.5, le=8)


class TypePrice(BaseModel):
    part_cost: float = Field(ge=0, le=1e6)
    profit: float = Field(ge=0, le=1e6)
    restart_cost: float = Field(ge=0, le=1e7)
    wake_cost: float = Field(ge=0, le=1e7)
    failure_cost: float = Field(ge=0, le=1e8)


class Settings(BaseModel):
    energy_price: float = Field(ge=0, le=1000)
    types: dict[str, TypePrice]


def create_app(db_path=None, run_loop=True, engine=None):
    clients: set[WebSocket] = set()

    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = engine or Engine(Database(db_path or os.getenv("DB_PATH", str(ROOT / "backend" / "data.db"))))
        task = asyncio.create_task(loop(app)) if run_loop else None
        yield
        if task:
            task.cancel()

    async def broadcast(app):
        if not clients:
            return
        text = json.dumps(app.state.engine.snapshot(), ensure_ascii=False)
        for ws in list(clients):
            try:
                await asyncio.wait_for(ws.send_text(text), 2)
            except Exception:
                clients.discard(ws)

    async def loop(app):
        while True:
            try:
                app.state.engine.tick()
                await broadcast(app)
            except Exception:
                log.exception("Canlı döngüde hata")
            await asyncio.sleep(TICK_SECONDS)

    app = FastAPI(title="Overclock", lifespan=lifespan)

    @app.exception_handler(EngineError)
    async def engine_error(_: Request, exc: EngineError):
        return JSONResponse({"detail": str(exc)}, 409)

    @app.get("/api/state")
    async def state():
        return app.state.engine.snapshot()

    @app.get("/api/meta")
    async def meta():
        return dict(faults=FAULTS, types={k: v["label"] for k, v in TYPES.items()},
                    units={k: v["unit"] for k, v in TYPES.items()},
                    features={k: dict(label=v[0], unit=v[1]) for k, v in FEATURES.items()})

    @app.get("/api/machines/{machine_id}")
    async def machine(machine_id: str):
        e = app.state.engine
        m = e.machine(machine_id)
        return dict(history=list(m.history), ranges=e.models[m.type].ranges())

    @app.patch("/api/machines/{machine_id}")
    async def rename(machine_id: str, body: MachineName):
        app.state.engine.rename(machine_id, body.name)
        await broadcast(app)
        return {"ok": True}

    @app.post("/api/machines/{machine_id}/readings", status_code=202)
    async def reading(machine_id: str, body: Reading, x_device_key: Optional[str] = Header(None)):
        key = os.getenv("DEVICE_KEY")
        if not key or x_device_key != key:
            raise HTTPException(401, "Cihaz anahtarı geçersiz veya sunucuda DEVICE_KEY tanımlı değil")
        app.state.engine.ingest(machine_id, body.model_dump())
        return {"ok": True}

    @app.post("/api/alerts/{alert_id}/decision")
    async def decide(alert_id: int, body: Decision):
        app.state.engine.decide(alert_id, body.action, body.by.strip() or "Karar verici", body.make_rule)
        await broadcast(app)
        return {"ok": True}

    @app.post("/api/alerts/{alert_id}/resolve")
    async def resolve(alert_id: int, body: By):
        app.state.engine.resolve(alert_id, body.by)
        await broadcast(app)
        return {"ok": True}

    @app.get("/api/rules")
    async def rules():
        return app.state.engine.rules()

    @app.patch("/api/rules/{rule_id}")
    async def rule_update(rule_id: int, body: RuleUpdate):
        app.state.engine.update_rule(rule_id, body.by, body.action, body.active)
        return app.state.engine.rules()

    @app.get("/api/report")
    async def report():
        return app.state.engine.report()

    @app.get("/api/settings")
    async def settings():
        return app.state.engine.db.settings()

    @app.put("/api/settings")
    async def save_settings(body: Settings):
        if set(body.types) != set(TYPES):
            raise HTTPException(422, "Bütün makine tiplerinin değerleri gönderilmeli")
        app.state.engine.db.save_settings({**app.state.engine.db.settings(), **body.model_dump()})
        return body

    @app.post("/api/simulation/fault")
    async def fault(body: Fault):
        app.state.engine.inject(body.machine_id, body.fault, body.severity)
        return {"ok": True}

    @app.post("/api/simulation/restart")
    async def restart():
        app.state.engine.restart()
        await broadcast(app)
        return {"ok": True}

    @app.post("/api/simulation")
    async def control(body: SimControl):
        e = app.state.engine
        if body.paused is not None:
            e.paused = body.paused
        if body.planned_hours is not None:
            e.planned = round(body.planned_hours * 60)
        await broadcast(app)
        return {"paused": e.paused, "planned_min": e.planned}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        clients.add(sock)
        try:
            await sock.send_text(json.dumps(app.state.engine.snapshot(), ensure_ascii=False))
            while True:
                await sock.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            clients.discard(sock)

    dist = ROOT / "frontend" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


app = create_app()
