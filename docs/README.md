# EnterpriseEngine contributor map

Start with the [project overview](../README.md) and [contribution workflow](../CONTRIBUTING.md). Use a branch from QpiAI dev. Keep the organization’s benchmark, dataset summaries and figures when bringing over engine changes.

- [Architecture](ARCHITECTURE.md) maps the A–L operating loop. [Company logic](COMPANY-LOGIC.md), [roles](roles-and-software.md) and [employee behavior](BEHAVIOUR.md) explain how the environment supplies business behavior.
- [Application handoffs](COMPANY-ERP-CONTRACT.md) and [registered lab](REGISTERED-QMS-LAB.md) explain which system owns a record.
- [Dataset provenance](../datasets/norvale-73d-codex/README.md) documents the 73-day trajectory. This checkout does not bundle the private simulator state or the original application volumes.
- [Norvale v2](../benchmarks/norvale-v2/README.md) is the frozen decision benchmark. Keep its tasks and results separate from new ontology experiments.
- [December 24 engineering checkpoint](HANDOFF.md) connects this release to the extraction harness and documents the experimental results.
- [Generating](GENERATING.md) covers new runs. No generation is required to inspect the code, run the offline tests or build the reference graph.

## Where to trace startup

The scenario is read by [simulate.py](../packages/environments/src/environments/norvale/simulate.py). [Provisioning](../packages/environments/src/environments/norvale/integrations/company_run/provision.sh) assembles configuration for the [company controller](../packages/environments/src/environments/norvale/native/company.py). [Catalog setup](../packages/environments/src/environments/norvale/native/recurring_extensions.py) binds the company to the shared engine.
