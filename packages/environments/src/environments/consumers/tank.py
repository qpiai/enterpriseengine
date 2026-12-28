"""TK-101 heated tank on the engine clock: plant state in the checkpoint, alarms as events.

The plant's checkpoint (components.sim.PlantState) is registered with the engine, so
Engine.fork() copies it with the queue. Six 10-second scans make one business minute. Config minutes count from the
minute the plant was registered, which is its scan 0.
"""

import hashlib
import math
import struct
from collections.abc import Sequence
from dataclasses import asdict

from components.sim import PlantInputs, PlantState, initial_state, step_until_event

COMPONENT = "process_tank"
KINDS = ("tank_run", "tank_boundary", "tank_operator", "tank_lot")
SCANS = 6


class _Step:
    """`n` scans reading `before` up to scan `at` and `after` from it on, without storing them."""

    def __init__(self, n, before, at=None, after=None):
        self.n, self.before, self.after = n, before, after
        self.at = n if at is None else at

    def __len__(self):
        return self.n

    def __getitem__(self, k):
        if not 0 <= k < self.n:
            raise IndexError(k)
        return self.before if k < self.at else self.after


class _FaultSeries(Sequence[float]):
    """Lazy O(1)-memory scan series with optional step/ramp fault and deterministic pseudo-Gaussian noise."""

    __slots__ = (
        "length",
        "base",
        "at_scan",
        "step_offset",
        "ramp_per_scan",
        "max_offset",
        "noise_std",
        "noise_seed",
        "channel_tag",
    )

    def __init__(
        self,
        length: int,
        base: float = 0.0,
        at_scan: int = 0,
        step_offset: float = 0.0,
        ramp_per_scan: float = 0.0,
        max_offset: float | None = None,
        noise_std: float = 0.0,
        noise_seed: int = 0,
        channel_tag: int = 0,
    ):
        self.length = length
        self.base = base
        self.at_scan = at_scan
        self.step_offset = step_offset
        self.ramp_per_scan = ramp_per_scan
        self.max_offset = max_offset
        self.noise_std = noise_std
        self.noise_seed = noise_seed
        self.channel_tag = channel_tag

    def __len__(self) -> int:
        return self.length

    def __getitem__(self, k: int | slice):
        if isinstance(k, slice):
            return [self[i] for i in range(*k.indices(self.length))]
        if not 0 <= k < self.length:
            raise IndexError(k)
        val = self.base
        if k >= self.at_scan and (self.step_offset or self.ramp_per_scan):
            offset = self.step_offset + self.ramp_per_scan * (k - self.at_scan)
            if self.max_offset is not None:
                if self.max_offset >= 0.0:
                    if offset > 0.0:
                        offset = min(offset, self.max_offset)
                    elif offset < 0.0:
                        offset = max(offset, -self.max_offset)
                else:
                    offset = max(offset, self.max_offset)
            val += offset
        if self.noise_std > 0.0:
            digest = hashlib.blake2b(struct.pack("<qqq", self.noise_seed, self.channel_tag, k), digest_size=16).digest()
            a, b = struct.unpack("<QQ", digest)
            u1 = (a + 1.0) / 18446744073709551617.0
            u2 = b / 18446744073709551616.0
            z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
            val += self.noise_std * z
        return val


def inputs(cfg, operator):
    """Rebuild the scan timeline from config and the recorded operator action."""
    n = cfg["horizon_minutes"] * SCANS
    feed = cfg["feed"]
    cut = operator["k"] if operator and operator["action"] == "pause" else n
    paused_feed = feed * cfg["pause_feed_scale"] if cut < n else feed
    steam_drop = cfg.get("steam_drop")
    if steam_drop:
        drop = steam_drop["at_minute"] * SCANS
        dropped_pressure = steam_drop["pressure"] if drop < n else 6.0
        ph = _Step(n, 6.0, drop, dropped_pressure)
    else:
        ph = _Step(n, 6.0)
    zero = _Step(n, 0.0)
    noise = cfg.get("noise") or {}
    noise_seed = int(noise.get("seed", 0))
    std_t = float(noise.get("T", 0.0))
    std_f = float(noise.get("F", 0.0))
    std_l = float(noise.get("L", 0.0))
    std_a = float(noise.get("A", 0.0))
    temp_drift = cfg.get("temp_drift")
    if temp_drift:
        drift_scan = temp_drift["at_minute"] * SCANS
        max_offset = temp_drift.get("max_offset")
        n_t = _FaultSeries(
            n,
            0.0,
            drift_scan,
            float(temp_drift.get("offset", 0.0)),
            float(temp_drift.get("ramp_per_minute", 0.0)) / SCANS,
            None if max_offset is None else float(max_offset),
            std_t,
            noise_seed,
            1,
        )
    else:
        n_t = _FaultSeries(n, noise_std=std_t, noise_seed=noise_seed, channel_tag=1) if std_t else zero
    n_f = _FaultSeries(n, noise_std=std_f, noise_seed=noise_seed, channel_tag=2) if std_f else zero
    n_l = _FaultSeries(n, noise_std=std_l, noise_seed=noise_seed, channel_tag=3) if std_l else zero
    n_a = _FaultSeries(n, noise_std=std_a, noise_seed=noise_seed, channel_tag=4) if std_a else zero
    return PlantInputs(
        Ff=_Step(n, feed, cut, paused_feed),
        Tf=_Step(n, 25.0),
        Ta=_Step(n, 20.0),
        Ph=ph,
        spT=_Step(n, 78.0),
        spL=_Step(n, 2.0),
        mT=_Step(n, 1),
        mF=_Step(n, 2),
        mL=_Step(n, 1),
        nT=n_t,
        nF=n_f,
        nL=n_l,
        nA=n_a,
    )


def register(engine):
    """Add the plant to a fresh engine and schedule its first scan chunk."""
    cfg = engine.config["tank"]
    if COMPONENT in engine.state:
        return
    state = initial_state(inputs(cfg, None))
    engine.register_component_state(
        COMPONENT,
        {"origin": engine.now, "plant": asdict(state), "alarm": None, "operator": None, "boundaries": [], "lots": {}},
    )
    engine.schedule("tank-run-0", "tank_run", engine.now, payload={})
    for lot in cfg["lots"]:
        engine.schedule(f"tank-lot-{lot['batch']}", "tank_lot", engine.now + lot["at_minute"], payload=lot)


def _scan(engine):
    return (engine.now - engine.state[COMPONENT]["origin"]) * SCANS


def _advance(engine):
    """Step the plant to the clock; an alarm becomes a tank_boundary event at this minute."""
    tank, cfg = engine.state[COMPONENT], engine.config["tank"]
    timeline = inputs(cfg, tank["operator"])
    plant = PlantState(**tank["plant"])
    target = min(_scan(engine), cfg["horizon_minutes"] * SCANS)
    while plant.k < target:
        limits = {} if tank["alarm"] else cfg["alarms"]
        plant, _, event = step_until_event(plant, timeline, target, limits)
        if event["kind"] == "alarm":
            tank["alarm"] = {"k": event["k"], "alarms": event["alarms"], "detected_at": engine.now}
            engine.schedule(f"tank-boundary-{event['k']}", "tank_boundary", engine.now, payload=tank["alarm"])
    tank["plant"] = asdict(plant)
    return plant


def handle(engine, kind, payload):
    tank, cfg = engine.state[COMPONENT], engine.config["tank"]
    if kind == "tank_run":
        _advance(engine)
        at = engine.now + cfg["chunk_minutes"]
        if _scan(engine) + cfg["chunk_minutes"] * SCANS <= cfg["horizon_minutes"] * SCANS:
            engine.schedule(f"tank-run-{at}", "tank_run", at, payload={})
    elif kind == "tank_boundary":
        tank["boundaries"].append(payload)
    elif kind == "tank_operator":
        if payload["action"] not in ("pause", "continue"):
            raise ValueError("Operator action must be pause or continue")
        tank["operator"] = {"action": payload["action"], "k": _scan(engine)}
    else:  # tank_lot: an inspection reads the AI-101 analyzer as of this minute
        plant = _advance(engine)
        tank["lots"][payload["batch"]] = {
            "item": payload["item"],
            "qty": payload["qty"],
            "at": engine.now,
            "reading": round(plant.analyzer, 4),
            "spec_min": cfg["alarms"]["AI-101"],
        }
