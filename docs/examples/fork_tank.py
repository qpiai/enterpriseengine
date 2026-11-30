"""Fork a heated tank at its alarm, run two operator actions, compare the outcomes (offline)."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from engine import Engine
from environments.consumers import tank

CONFIG = {
    "horizon_minutes": 1440,
    "chunk_minutes": 5,
    "feed": 15.0,
    "pause_feed_scale": 0.3,
    "steam_drop": {"at_minute": 60, "pressure": -0.75},
    "alarms": {"pvT": 65.0, "AI-101": 96.0},
    "lots": [
        {"batch": "L1", "item": "FG", "qty": 40, "at_minute": 30},
        {"batch": "L2", "item": "FG", "qty": 60, "at_minute": 600},
    ],
}
ORDER = 100


class Plant:
    config = {"tank": CONFIG}
    handle = staticmethod(tank.handle)


def open_engine(path):
    engine = Engine(path, Plant(), seed=7, native=None, providers=None, monotonic=monotonic)
    tank.register(engine)
    return engine


def advance(engine, start, stop):
    """Run to `stop`, returning [minute, temperature, purity] every 5 minutes."""
    points = []
    for minute in range(start, stop + 1, 5):
        engine.run(until=minute)
        plant = engine.state[tank.COMPONENT]["plant"]
        points.append([minute, plant["T"], plant["analyzer"]])
    return points


def experiment():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = open_engine(root / "source")
        shared = []
        while not source.state[tank.COMPONENT]["alarm"]:
            shared += advance(source, source.now + 5 if shared else 0, source.now + 5 if shared else 0)
        fork_at = source.now
        result = {"shared": shared, "alarm": source.state[tank.COMPONENT]["alarm"], "branches": {}}
        for action in ("pause", "continue"):
            branch = open_engine(source.fork(root / action))
            branch.schedule("operator", "tank_operator", fork_at + 1, payload={"action": action})
            points = advance(branch, fork_at + 5, 600)
            branch.run(until=605)
            lots = branch.state[tank.COMPONENT]["lots"].values()
            stock = sum(x["qty"] for x in lots if x["reading"] >= x["spec_min"])
            result["branches"][action] = {
                "points": points,
                "purity_L2": branch.state[tank.COMPONENT]["lots"]["L2"]["reading"],
                "released": stock,
                "short": max(0, ORDER - stock),
            }
        return result


if __name__ == "__main__":
    data = experiment()
    print(f"alarm at minute {data['alarm']['k'] / tank.SCANS:.0f}, detected and forked at {data['alarm']['detected_at']}")
    for name, branch in data["branches"].items():
        print(json.dumps({"action": name, **{k: v for k, v in branch.items() if k != "points"}}))
