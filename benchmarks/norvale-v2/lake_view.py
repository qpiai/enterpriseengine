"""Temporally pure, role-scoped observable lake reader and sandbox exporter.

Guarantees:
- Never reads `private/`, `trace.jsonl`, or `heartbeat.json`.
- Pins exact (source, entity, native_id, content_hash) from `observable/lake/manifests/{as_of}.json`.
- Exports clean, browsable per-task sandboxes grouped by application directory (`erp/`, `mes/`,
  `qms/`, `plm/`, `mail/`, `matrix/`, `calendar/`, `tickets/`, `master/`) so Codex runs in
  `-s read-only -C <sandbox_dir>` with zero access to future dates, forbidden roles, or ground truth.
"""

from __future__ import annotations

import json
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

DEFAULT_RUN_DIR = Path("/data/runs/2026-12-08/live-180d-codex")

ROLE_EMAILS: dict[str, set[str]] = {
    "BUYER": {"priya.nair@norvale.test", "hannah.lindner@norvale.test", "buyer@norvale.test"},
    "SC_MGR": {"vikram.desai@norvale.test", "scm_mgr@norvale.test"},
    "PLANNER": {"wei.chen@norvale.test", "planner@norvale.test"},
    "QA_MGR": {"aisha.bello@norvale.test", "qa@norvale.test"},
    "PROC_ENG": {"marco.ruiz@norvale.test", "proc_eng@norvale.test"},
    "PLANT_MGR": {"tomas.lindqvist@norvale.test", "plant_mgr@norvale.test"},
    "SALES": {"emma.clarke@norvale.test", "lucas.meyer@norvale.test", "sales@norvale.test"},
    "CFO": {"claire.moreau@norvale.test", "finance@norvale.test"},
}

ROLE_ALLOWED_ENTITIES: dict[str, set[str]] = {
    "SALES": {
        "Sales Order",
        "Customer",
        "Delivery Note",
        "Sales Invoice",
        "Item",
        "Directory Account",
        "Calendar Event",
    },
    "BUYER": {
        "Purchase Order",
        "Supplier",
        "Supplier Quotation",
        "Purchase Receipt",
        "Item",
        "Stock Ledger Entry",
        "Stock Entry",
        "Batch",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
    "SC_MGR": {
        "Purchase Order",
        "Supplier",
        "Supplier Quotation",
        "Purchase Receipt",
        "Sales Order",
        "Delivery Note",
        "Item",
        "Stock Ledger Entry",
        "Stock Entry",
        "Batch",
        "Work Order",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
    "PLANNER": {
        "Work Order",
        "MES Manufacturing Order",
        "mrp.production",
        "mrp.workcenter.productivity",
        "MES BOM",
        "BOM",
        "Item",
        "Stock Ledger Entry",
        "Stock Entry",
        "Batch",
        "Sales Order",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
    "QA_MGR": {
        "Non Conformance",
        "Quality Inspection",
        "Quality Inspection Workflow",
        "Quality Action",
        "QMS Sample Reference",
        "Norvale QMS Disposition",
        "Norvale Dispatch Lease",
        "Batch",
        "Item",
        "Work Order",
        "Delivery Note",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
    "PROC_ENG": {
        "InvenTree Publication",
        "InvenTree BOM",
        "BOM",
        "MES BOM",
        "Item",
        "Non Conformance",
        "Quality Inspection",
        "Quality Action",
        "MES Manufacturing Order",
        "Work Order",
        "Gitea Issue",
        "Gitea Comment",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
    "PLANT_MGR": {
        "Work Order",
        "MES Manufacturing Order",
        "mrp.production",
        "mrp.workcenter.productivity",
        "Non Conformance",
        "Quality Inspection",
        "Quality Action",
        "Norvale QMS Disposition",
        "Gitea Issue",
        "Gitea Comment",
        "Item",
        "Batch",
        "ToDo",
        "Directory Account",
        "Calendar Event",
    },
}


@dataclass(frozen=True)
class ObservableRecord:
    source: str
    source_kind: str
    entity: str
    native_id: str
    content_hash: str
    business_date: str
    payload: dict[str, Any]

    @property
    def canonical_id(self) -> str:
        return f"{self.entity}/{self.native_id}"


def classify_source(source_name: str) -> str:
    for suffix in ("erp", "qms", "plm", "mail", "matrix", "calendar", "tickets", "master"):
        if source_name.endswith(f"-{suffix}"):
            return suffix
    if "mes" in source_name.lower():
        return "mes"
    return "other"


def _record_visible_to_role(rec: ObservableRecord, role: str) -> bool:
    if role == "ALL":
        return True
    emails = ROLE_EMAILS.get(role, set())
    if rec.source_kind == "mail":
        sender = str(rec.payload.get("sender", "")).lower()
        recipients = str(rec.payload.get("recipients", "")).lower()
        return any(e in sender or e in recipients for e in emails)
    if rec.source_kind == "matrix":
        if role in {"SALES", "BUYER"}:
            # Sales and Buyer do not have access to plant QA/engineering rooms
            body = str(rec.payload.get("body", "")).lower()
            if role == "SALES":
                return "sal-ord" in body or "customer" in body
            return "pur-ord" in body or "supplier" in body
        return True
    allowed = ROLE_ALLOWED_ENTITIES.get(role)
    return True if allowed is None else (rec.entity in allowed)


class ObservableLakeView:
    def __init__(self, run_dir: Path | str = DEFAULT_RUN_DIR) -> None:
        self.run_dir = Path(run_dir)
        self.lake_dir = self.run_dir / "observable" / "lake"
        self.manifests_dir = self.lake_dir / "manifests"
        self.delta_glob = str(self.lake_dir / "delta" / "*.parquet")
        self._con = duckdb.connect()
        self._cache: dict[str, list[ObservableRecord]] = {}

    def available_dates(self) -> list[str]:
        return sorted(p.stem for p in self.manifests_dir.glob("*.json"))

    def load_snapshot(self, as_of: str, role: str = "ALL") -> list[ObservableRecord]:
        if as_of not in self._cache:
            manifest_path = self.manifests_dir / f"{as_of}.json"
            if not manifest_path.exists():
                raise FileNotFoundError(f"No manifest for {as_of}")
            manifest = json.loads(manifest_path.read_text())
            wanted: dict[tuple[str, str, str], str] = {}
            for src, entities in manifest["sources"].items():
                for ent, info in entities.items():
                    for nid, chash in info.get("records", {}).items():
                        wanted[(src, ent, str(nid))] = chash

            rows = self._con.execute(
                f"""
                SELECT source, entity, native_id, content_hash, business_date, payload
                FROM read_parquet('{self.delta_glob}')
                WHERE business_date <= ?
                """,
                [as_of],
            ).fetchall()

            pinned: dict[tuple[str, str, str], ObservableRecord] = {}
            for src, ent, nid, chash, bdate, payload_str in rows:
                key = (src, ent, str(nid))
                if wanted.get(key) == chash and key not in pinned:
                    pinned[key] = ObservableRecord(
                        source=src,
                        source_kind=classify_source(src),
                        entity=ent,
                        native_id=str(nid),
                        content_hash=chash,
                        business_date=str(bdate),
                        payload=json.loads(payload_str),
                    )
            self._cache[as_of] = list(pinned.values())

        if role == "ALL":
            return list(self._cache[as_of])
        return [r for r in self._cache[as_of] if _record_visible_to_role(r, role)]

    def export_sandbox(self, sandbox_dir: Path, as_of: str, role: str = "ALL") -> dict[str, int]:
        """Materialize a clean, browsable observable-only workspace for Codex."""
        if sandbox_dir.exists():
            shutil.rmtree(sandbox_dir)
        sandbox_dir.mkdir(parents=True, exist_ok=True)

        recs = self.load_snapshot(as_of=as_of, role=role)
        grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in recs:
            grouped[(r.source_kind, r.entity)].append(
                {
                    "canonical_id": r.canonical_id,
                    "source": r.source_kind,
                    "entity": r.entity,
                    "native_id": r.native_id,
                    "business_date": r.business_date,
                    "payload": r.payload,
                }
            )

        counts: dict[str, int] = {}
        for (src_kind, ent), rows in sorted(grouped.items()):
            rows.sort(key=lambda x: (x["business_date"], x["native_id"]))
            out_dir = sandbox_dir / src_kind
            out_dir.mkdir(parents=True, exist_ok=True)
            safe_ent = ent.replace(" ", "_").replace("/", "_")
            out_file = out_dir / f"{safe_ent}.jsonl"
            out_file.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
            counts[f"{src_kind}/{safe_ent}.jsonl"] = len(rows)

        readme = (
            f"# Norvale Observable Snapshot\n\n"
            f"- Cutoff business date: `{as_of}`\n"
            f"- Acting role visibility: `{role}`\n"
            f"- Total visible records: `{len(recs)}`\n\n"
            f"Each subdirectory (`erp/`, `mes/`, `qms/`, `plm/`, `mail/`, `matrix/`, `calendar/`, "
            f"`tickets/`, `master/`) contains JSONL files with one record per line (`canonical_id`, "
            f"`business_date`, `payload`). Only records visible to `{role}` on or before `{as_of}` are present.\n"
        )
        (sandbox_dir / "README.md").write_text(readme)
        return counts
