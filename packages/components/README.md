<div align="center">

# Components

**Reusable parts for building a company.**

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)
![components 0.1.0](https://img.shields.io/badge/components-0.1.0-76b900)
![Offline tests: no API keys](https://img.shields.io/badge/offline_tests-no_API_keys-76b900)

[Quickstart](#quickstart) · [What is inside](#what-is-inside) · [How it works](#how-it-works) · [Main README](../../README.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="../../docs/assets/tank-still.png">
  <img src="../../docs/assets/tank.gif" alt="A heated tank loses its steam at minute 60. Its temperature falls below the 65 degree alarm at minute 71. The purity meter falls below 96 percent only later, between minutes 80 and 85." width="900">
</picture>

<sub>Temperature and purity come from a real engine run, sampled every 5 minutes and joined by straight lines.</sub>

</div>

`components` are the building blocks of a company: a plant, a role, a shopfloor, and so on. Each component can hold its own physics and prompts, so you can mutate a policy, swap a stack, or build a different type of business without touching the engine.

It enables developers to:

- **Simulate:** step a physical tank with heat, level, valves, sensors and alarms.
- **Vary:** generate seeded weekly demand, where the same seed gives the same weeks.
- **Describe:** declare machines, stock, suppliers, orders and checks, and have the links between them validated.
- **Connect:** talk to ERPNext and the quality system through small clients.

## Quickstart

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/). No Docker, API keys or model calls.

```bash
git clone https://github.com/qpiai/enterpriseengine.git && cd enterpriseengine
uv sync --locked --all-packages
```

### Break a tank

Save this as `tank.py` and run `uv run python tank.py`:

```python
from components.sim import PlantInputs, initial_state, step_until_event

N = 120 * 6  # two hours; six 10-second scans per minute


def steady(value):
    return [value] * N


inputs = PlantInputs(
    Ff=steady(15.0), Tf=steady(25.0), Ta=steady(20.0),  # feed m³/h, feed °C, air °C
    Ph=[6.0] * 360 + [-0.75] * 360,                     # steam pressure in bar above air, lost at minute 60
    spT=steady(78.0), spL=steady(2.0),                  # targets: 78 °C, 2 m deep
    mT=steady(1), mF=steady(2), mL=steady(1),           # heat, steam and level control modes
    nT=steady(0.0), nF=steady(0.0), nL=steady(0.0),     # sensor errors
)
state = initial_state(inputs)
# pvT is the temperature sensor. k is the scan number.
state, samples, event = step_until_event(state, inputs, N, {"pvT": 65.0})
print(f"{event['kind']} at minute {event['k'] / 6:.1f}: {event['alarms']['pvT']:.1f} °C")
```

```text
alarm at minute 71.0: 65.0 °C
```

Steam stops at minute 60. The tank's temperature sensor crosses the 65 °C alarm 11 minutes later. The reading is just under 65 and rounds up in print.

### Connect some parts

Save this as `factory.py` and run `uv run python factory.py`:

```python
from components.catalog import manifest, registry


def part(id, type, config, state, **relations):
    return {"id": id, "type": type, "config": config, "state": state,
            "parameters": {}, "policies": {}, "relations": relations}


factory = registry().resolve(manifest([
    part("mixer", "factory.workstation.v1", {"name": "Mixer", "capacity": 1}, {"available": True}),
    part("job", "factory.work_order.v1", {"number": "WO-1", "quantity": 8}, {"completed": 0}, workstation="mixer"),
    part("check", "factory.quality_check.v1", {"specification": "pH"}, {"passed": False}, work_order="job"),
]))
print(list(factory))
```

```text
['mixer', 'job', 'check']
```

The job points at the mixer, and the check points at the job. A link to a part that does not exist, or to the wrong type, is refused.

## What is inside

| You need | Use | What it is |
| --- | --- | --- |
| 🌡️ A tank | `components.sim` | Physics, controllers, sensor delay and alarms |
| 📈 Customers | `components.weekly_demand` | Seeded weekly demand |
| 🏭 A factory | `components.factory` | Declarations for workstation, warehouse, supplier, purchase order, work order and quality check |
| 🧾 ERPNext | `components.erp_client` | A small client that acts as one user |
| 🧪 Quality | `components.qms` | Inspections, release and dispatch permission |
| 🧴 Norvale | `components.norvale` | Declarations for Norvale's basic records |
| 🔗 The catalog | `components.catalog` | Every declared part, in one registry |

## How it works

1. **A part declares itself.** Its type, settings, state, events and allowed links.
2. **The registry checks the parts together.** The registry knows every kind of part, and a manifest lists the ones you use. Wrong types and missing links are refused.
3. **The engine holds the state.** State you register with the engine is saved with the run and copied by a fork.
4. **The part moves with the clock.** The tank advances to the current minute and reports an alarm as an event.

Factory parts are declarations: they describe records and links but do not act by themselves. The tank and weekly demand have behaviour.

## How the packages fit

| Package | Think of it as | What it does |
| --- | --- | --- |
| [engine](../engine/README.md) | The clock | Moves time, saves every step, copies a run |
| **components** (this one) | The parts | Tanks, stock, demand and application clients |
| [environments](../environments/README.md) | The company | Norvale: its people, rules and real software |

`components` builds on `engine`. `environments` builds on both.

## Reference

- [Fork the tank and compare two decisions](../../docs/examples/fork_tank.py)
- [Book packing work from weekly demand](../../docs/examples/demand_packing.py)
- [Changelog](CHANGELOG.md)

```bash
uv run python -m unittest discover -s contracts -p 'test_component_catalog.py'
uv run python -m unittest discover -s contracts -p 'test_process_tank.py'
```

## Limits

- The tank is one specific heated process tank, not a general chemistry simulator.
- The ERPNext and quality clients need a running site. They are not simulators.
