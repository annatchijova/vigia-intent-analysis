"""Bundle normalizer for the VIGÍA web UI.

The corpus under ``results/``, ``cases/`` and ``results/legacy-vigia-package/`` holds three
incompatible bundle families (documented in ``docs/vigia-before/docs/EXECUTION_MODES.md``):

- ``ebs_v1``            — sealed EBS v1 pipeline bundle (``bundle_version``,
                          ``evidence_graph``, ``decision_trace``, ``integrity``).
- ``agent_audit``       — ``vigia_agent.py::_seal_bundle()`` output
                          (``agent_verdict``, ``audit_trail``, ``pipeline_results``;
                          numbers serialized as exact Fractions).
- ``mcp_investigation`` — Mode 2 Claude Code / MCP investigation bundle
                          (``findings[]``, ``tool_execution_log[]``); field names
                          vary within the family.

Invariants honored here:

- Verdicts are copied verbatim from the bundle — never computed, never
  reconciled. When a bundle carries more than one verdict-bearing field
  (e.g. EBS v1 sealed ``decision_trace.decision`` vs ``caie_analysis.verdict``,
  see docs/vigia-before/docs/VIGIA_TECHNICAL_STATE_EN.md §12.3), ALL are emitted and a
  ``verdict_disagreement`` flag is set when they differ.
- Serialized Fractions ``{"__fraction__": true, "num": N, "den": D}`` are
  rendered as the exact string ``"N/D"``. They are never converted to float:
  exact arithmetic is a stated Daubert property of the deterministic core.
- Missing fields become ``None`` plus an entry in ``warnings[]`` — never
  an invented value. Unrecognized documents are labeled ``unknown`` and
  render raw only (honest degradation).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

SCHEMA_EBS_V1 = "ebs_v1"
SCHEMA_AGENT_AUDIT = "agent_audit"
SCHEMA_MCP = "mcp_investigation"
SCHEMA_UNKNOWN = "unknown"

_KNOWN_VERDICTS = ("NOISE", "SUSPICION", "INTENT", "MALICE", "ABSTAIN")


# ---------------------------------------------------------------------------
# Fractions
# ---------------------------------------------------------------------------

def _is_exact_int(value: Any) -> bool:
    """R10-4: `bool` es subclase de `int` en Python, asi que
    `isinstance(True, int)` es True. `Number.isInteger(true)` en JS es False.
    Las dos copias del predicado deben decir lo mismo — en un sistema cuya
    propiedad declarada es la aritmetica exacta, `{"num": true, "den": 1}` no
    es la fraccion 1/1: es un campo con el tipo equivocado, y mostrarlo como
    `True/1` (o peor, `1/True`) lo presenta como si fuera un valor.

    Lo verifica tests/test_r10_4_fraction_bool.py contra la copia de app.js.
    """
    return isinstance(value, int) and not isinstance(value, bool)


def is_serialized_fraction(obj: Any) -> bool:
    return (
        isinstance(obj, dict)
        and obj.get("__fraction__") is True
        and _is_exact_int(obj.get("num"))
        and _is_exact_int(obj.get("den"))
    )


def claims_to_be_fraction(obj: Any) -> bool:
    """Lleva la etiqueta `__fraction__` pero no pasa el predicado. Un bundle
    ajeno puede traer esto; se declara en vez de mostrarlo como una fraccion."""
    return (isinstance(obj, dict) and obj.get("__fraction__") is True
            and not is_serialized_fraction(obj))


def fraction_display(obj: Any) -> Optional[str]:
    """Exact ``"N/D"`` rendering of a serialized Fraction. No float ever."""
    if not is_serialized_fraction(obj):
        return None
    return f"{obj['num']}/{obj['den']}"


def decode_fractions(obj: Any, warnings: Optional[list] = None,
                     label: str = "") -> Any:
    """Recursively replace serialized Fractions with a display-safe dict.

    ``{"__fraction__":true,"num":N,"den":D}`` becomes
    ``{"is_fraction":true,"display":"N/D","num":N,"den":D}``.
    Integers stay exact; nothing is coerced to float.

    R10-4: un dict etiquetado `__fraction__` cuyos campos no son enteros
    exactos NO se convierte —se deja crudo— y, si hay una lista de warnings,
    se declara. Mostrar `True/1` como si fuera una fraccion seria inventar un
    valor, que es justo lo que el docstring del modulo prohibe.
    """
    if claims_to_be_fraction(obj) and warnings is not None:
        warnings.append(
            f"{label or 'campo'}: lleva la etiqueta __fraction__ pero num/den "
            f"no son enteros exactos (num={type(obj.get('num')).__name__}, "
            f"den={type(obj.get('den')).__name__}) — mostrado sin convertir"
        )
    if is_serialized_fraction(obj):
        return {
            "is_fraction": True,
            "display": fraction_display(obj),
            "num": obj["num"],
            "den": obj["den"],
        }
    if isinstance(obj, dict):
        return {k: decode_fractions(v, warnings, f"{label}.{k}" if label else k)
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [decode_fractions(v, warnings, f"{label}[{i}]")
                for i, v in enumerate(obj)]
    return obj


def _decode_extra(warnings: list, payload: dict) -> dict:
    """`extra` de cada normalizador: decodifica fracciones declarando los
    dicts que se dicen fraccion y no lo son (R10-4)."""
    return decode_fractions(payload, warnings, "extra")


def _scalar_display(value: Any) -> Any:
    """Render a scalar that may be a serialized Fraction as its display form."""
    if is_serialized_fraction(value):
        return fraction_display(value)
    return value


# ---------------------------------------------------------------------------
# R10-1 — Coercion de forma en el limite
#
# Un bundle puede venir de un tercero (otra pericia, la contraparte): la UI
# existe justamente para inspeccionarlo. Un campo con el tipo equivocado
# —`timestamp` numerico, `artifacts` como string en vez de lista— hacia
# explotar al renderizador (`.slice`/`.join`/`.map` sobre lo que no era), y el
# router mostraba "La peticion fallo", misatribuyendo a la red un bundle
# malformado.
#
# Este es el limite entre un archivo no confiable y la forma de display: acá se
# coacciona y se DECLARA. Nunca se inventa un valor y nunca se retipa en
# silencio — el desajuste entra a `warnings[]`, que la UI ya muestra.
# ---------------------------------------------------------------------------

def coerce_text(value: Any, label: str, warnings: list) -> Any:
    """Devuelve texto (o None). Un valor no textual se muestra como texto y el
    desajuste de forma queda registrado."""
    if value is None or isinstance(value, str):
        return value
    warnings.append(
        f"{label}: se esperaba texto, se encontro {type(value).__name__} "
        f"— mostrado como texto"
    )
    return str(value)


def coerce_list(value: Any, label: str, warnings: list) -> list:
    """Devuelve una lista. Un escalar se envuelve en una lista de un elemento;
    el desajuste queda registrado."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    warnings.append(
        f"{label}: se esperaba lista, se encontro {type(value).__name__} "
        f"— envuelto en una lista de un elemento"
    )
    return [value]


def coerce_dict(value: Any, label: str, warnings: list) -> dict:
    """Return a mapping or an empty display-safe mapping with a warning."""
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    warnings.append(
        f"{label}: se esperaba objeto, se encontro {type(value).__name__} "
        f"— mostrado como estructura vacia"
    )
    return {}


def coerce_entry_text(entries: Any, fields: tuple, label: str,
                      warnings: list) -> list:
    """Aplica `coerce_text` a `fields` en cada entrada de una lista de dicts."""
    out = []
    for idx, entry in enumerate(coerce_list(entries, label, warnings)):
        if not isinstance(entry, dict):
            warnings.append(
                f"{label}[{idx}]: se esperaba un objeto, se encontro "
                f"{type(entry).__name__} — omitido"
            )
            continue
        fixed = dict(entry)
        for field in fields:
            if field in fixed:
                fixed[field] = coerce_text(
                    fixed[field], f"{label}[{idx}].{field}", warnings)
        out.append(fixed)
    return out


# ---------------------------------------------------------------------------
# Schema detection
# ---------------------------------------------------------------------------

def detect_schema(doc: Any) -> str:
    """Classify a parsed bundle document. Each detector requires at least two
    marker keys so a single stray field cannot misfile a bundle."""
    if not isinstance(doc, dict):
        return SCHEMA_UNKNOWN

    if "bundle_version" in doc and (
        "evidence_graph" in doc or "decision_trace" in doc
    ) and "integrity" in doc:
        return SCHEMA_EBS_V1

    # agent_verdict is absent in pre-B-097 legacy agent bundles; the
    # audit_trail + pipeline_results pair identifies the family regardless.
    if ("audit_trail" in doc and "pipeline_results" in doc) or (
        "agent_verdict" in doc
        and ("audit_trail" in doc or "pipeline_results" in doc)
    ):
        return SCHEMA_AGENT_AUDIT

    if ("findings" in doc or "tool_execution_log" in doc) and (
        "overall_verdict" in doc
        or "refutation_gate_log" in doc
        or "mitre_ttps_aggregate" in doc
    ):
        return SCHEMA_MCP

    return SCHEMA_UNKNOWN


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _first_key(doc: dict, keys: tuple, warnings: list, label: str) -> Any:
    """Return the first present key's value; warn (once) when all are absent."""
    for k in keys:
        if k in doc:
            return doc[k]
    warnings.append(f"missing field: {label} (looked for {', '.join(keys)})")
    return None


def _verdict_entry(source: str, verdict: Any, confidence: Any = None,
                   raw_pointer: str = "") -> dict:
    return {
        "source": source,
        "verdict": verdict,
        "confidence": _scalar_display(confidence),
        "raw_pointer": raw_pointer,
    }


def _disagreement(verdicts: list) -> bool:
    """True when two verdict entries on the canonical NOISE..MALICE/ABSTAIN
    scale differ. Entries in other vocabularies (e.g. abduction hypotheses
    like SUSPICION_DETECTED) are shown but never counted as disagreement —
    they are not verdicts."""
    seen = {
        v["verdict"] for v in verdicts
        if isinstance(v["verdict"], str) and v["verdict"] in _KNOWN_VERDICTS
    }
    return len(seen) > 1


# ---------------------------------------------------------------------------
# Per-schema normalizers
# ---------------------------------------------------------------------------

def _normalize_ebs_v1(doc: dict, warnings: list) -> dict:
    decision_trace = coerce_dict(doc.get("decision_trace"), "decision_trace", warnings)
    caie = coerce_dict(doc.get("caie_analysis"), "caie_analysis", warnings)
    integrity = coerce_dict(doc.get("integrity"), "integrity", warnings)

    verdicts = []
    if "decision" in decision_trace:
        verdicts.append(_verdict_entry(
            "decision_trace.decision (sealed EBS decision)",
            decision_trace.get("decision"),
            raw_pointer="/decision_trace/decision",
        ))
    else:
        warnings.append("missing field: decision_trace.decision")
    if "verdict" in caie:
        verdicts.append(_verdict_entry(
            "caie_analysis.verdict (CAIE forensic verdict)",
            caie.get("verdict"),
            confidence=caie.get("confidence"),
            raw_pointer="/caie_analysis/verdict",
        ))

    return {
        "case_id": caie.get("case_id") or doc.get("bundle_id"),
        "sealed_at": integrity.get("sealed_at") or doc.get("timestamp"),
        "verdicts": verdicts,
        "findings": [],
        "tool_log": {"present": False, "entry_count": 0, "chain_version": None},
        "audit_trail": {"present": False, "entry_count": 0, "entries_preview": []},
        "integrity": {
            "bundle_hash": integrity.get("bundle_hash"),
        },
        "extra": _decode_extra(warnings, {
            "decision_trace": decision_trace,
            "caie_reason": caie.get("reason"),
            "caie_composite_score": caie.get("composite_score"),
            "caie_peirce_chain": caie.get("peirce_chain"),
            "config_attestation": doc.get("config_attestation"),
        }),
    }


def _normalize_agent_audit(doc: dict, warnings: list) -> dict:
    audit = coerce_dict(doc.get("audit_trail"), "audit_trail", warnings)
    pipeline = coerce_dict(doc.get("pipeline_results"), "pipeline_results", warnings)
    abduction = coerce_dict(pipeline.get("abduction"), "pipeline_results.abduction", warnings)
    entries = coerce_list(audit.get("entries"), "audit_trail.entries", warnings)

    verdicts = []
    if "agent_verdict" in doc:
        verdicts.append(_verdict_entry(
            "agent_verdict (sealed agent bundle)",
            doc.get("agent_verdict"),
            raw_pointer="/agent_verdict",
        ))
    else:
        warnings.append(
            "missing field: agent_verdict (pre-B-097 legacy agent bundle)"
        )
    if "best_hypothesis" in abduction:
        verdicts.append(_verdict_entry(
            "pipeline_results.abduction.best_hypothesis",
            abduction.get("best_hypothesis"),
            confidence=abduction.get("confidence"),
            raw_pointer="/pipeline_results/abduction/best_hypothesis",
        ))

    signals = coerce_list(pipeline.get("signals"), "pipeline_results.signals", warnings)
    findings = []
    for i, sig in enumerate(signals):
        if not isinstance(sig, dict):
            warnings.append(f"signal[{i}] is not an object; skipped")
            continue
        findings.append({
            "id": sig.get("artifact_id"),
            "title": sig.get("description"),
            "verdict": None,          # pipeline signals carry no per-signal verdict
            "confidence": _scalar_display(sig.get("confidence")),
            "status": None,
            "peirce": None,
            "mitre_ttps": [],
            "kind": "pipeline_signal",
            "evidence_type": sig.get("evidence_type"),
            "source": sig.get("source"),
            "z_score": _scalar_display(sig.get("z_score")),
            "raw_pointer": f"/pipeline_results/signals/{i}",
        })

    preview = []
    for e in entries[:20]:
        if isinstance(e, dict):
            preview.append({
                "seq": e.get("seq"),
                # R10-1: el front rebana este campo; si no es texto, explota.
                "timestamp": coerce_text(e.get("timestamp"),
                                         "audit_trail.timestamp", warnings),
                "action": e.get("action"),
                "tool": e.get("tool"),
                "note": e.get("note"),
            })

    return {
        "case_id": doc.get("case_id"),
        "sealed_at": doc.get("analysis_timestamp"),
        "verdicts": verdicts,
        "findings": findings,
        "tool_log": {"present": False, "entry_count": 0, "chain_version": None},
        "audit_trail": {
            "present": bool(entries),
            "entry_count": audit.get("total_entries", len(entries)),
            "entries_preview": preview,
        },
        "integrity": {
            "evidence_sha256": doc.get("evidence_sha256"),
            "runtime_fingerprint": doc.get("runtime_fingerprint"),
        },
        "extra": _decode_extra(warnings, {
            "narrative": doc.get("narrative"),
            "abduction": abduction,
            "signal_stats": doc.get("signal_stats"),
            "sans_compliance": doc.get("sans_compliance"),
            "iterations_executed": doc.get("iterations_executed"),
            "self_corrections_applied": doc.get("self_corrections_applied"),
            "evidence_path": doc.get("evidence_path"),
        }),
    }


def _normalize_mcp_finding(f: dict, idx: int, warnings: list) -> dict:
    fid = f.get("finding_id", f.get("id"))
    if fid is None:
        warnings.append(f"finding[{idx}]: no finding_id/id")

    peirce = f.get("peirce_chain")
    if not isinstance(peirce, dict):
        flat = {k: f.get(k) for k in ("firstness", "secondness", "thirdness")}
        peirce = flat if any(v is not None for v in flat.values()) else None
    if peirce is None:
        warnings.append(f"finding[{idx}] ({fid}): no Peirce chain fields")

    artifacts = f.get("artifacts")
    if artifacts is None and f.get("artifact") is not None:
        artifacts = [f["artifact"]]

    return {
        "id": fid,
        "title": f.get("title"),
        "verdict": f.get("verdict"),
        "confidence": _scalar_display(f.get("confidence")),
        "status": f.get("status"),
        "peirce": peirce,
        "carnegie": f.get("carnegie_pattern", f.get("carnegie")),
        "mitre_ttps": coerce_list(f.get("mitre_ttps", f.get("mitre")),
                                  f"finding[{idx}].mitre_ttps", warnings),
        "devil_advocate": f.get("devil_advocate"),
        "corroboration": f.get("corroboration"),
        "artifacts": coerce_list(artifacts, f"finding[{idx}].artifacts", warnings),
        "tools_used": coerce_list(f.get("tools_used"),
                                  f"finding[{idx}].tools_used", warnings),
        "kind": "finding",
        "raw_pointer": f"/findings/{idx}",
    }


def _normalize_mcp(doc: dict, warnings: list) -> dict:
    raw_findings = coerce_list(doc.get("findings"), "findings", warnings)
    findings = [
        _normalize_mcp_finding(f, i, warnings)
        for i, f in enumerate(raw_findings)
        if isinstance(f, dict)
    ]

    verdicts = []
    if "overall_verdict" in doc:
        verdicts.append(_verdict_entry(
            "overall_verdict",
            doc.get("overall_verdict"),
            confidence=doc.get("overall_confidence"),
            raw_pointer="/overall_verdict",
        ))
    else:
        warnings.append("missing field: overall_verdict")

    tool_log = coerce_list(doc.get("tool_execution_log"), "tool_execution_log", warnings)
    chain_version = None
    if tool_log and isinstance(tool_log[0], dict):
        chain_version = tool_log[0].get("chain_version", "1")

    integrity = coerce_dict(doc.get("integrity"), "integrity", warnings)
    ts = _first_key(
        doc, ("analysis_timestamp", "investigation_timestamp", "report_generated"),
        warnings, "timestamp",
    )

    return {
        "case_id": doc.get("case_id"),
        "sealed_at": ts,
        "verdicts": verdicts,
        "findings": findings,
        "tool_log": {
            "present": bool(tool_log),
            "entry_count": len(tool_log),
            "chain_version": chain_version,
            "chain_tip_sha256": doc.get("chain_tip_sha256"),
            "entries": decode_fractions(coerce_entry_text(
                tool_log, ("timestamp", "entry_hash", "prev_hash"),
                "tool_execution_log", warnings), warnings, "tool_execution_log"),
        },
        "audit_trail": {"present": False, "entry_count": 0, "entries_preview": []},
        "integrity": {
            "bundle_hash": integrity.get("bundle_hash"),
            "evidence_hash": doc.get("evidence_hash"),
        },
        "extra": _decode_extra(warnings, {
            "verdict_rationale": doc.get("verdict_rationale"),
            "mitre_ttps_aggregate": doc.get("mitre_ttps_aggregate"),
            "refutation_gate_log": doc.get("refutation_gate_log"),
            "known_limitations": doc.get("known_limitations"),
            "self_corrections": doc.get(
                "self_corrections",
                doc.get("self_correction_events", doc.get("self_correction")),
            ),
            "mode": doc.get("mode", doc.get("investigation_mode")),
            "examiner": doc.get("examiner", doc.get("investigator")),
            "daubert_admissible": doc.get("daubert_admissible"),
        }),
    }


def _normalize_unknown(doc: dict, warnings: list) -> dict:
    warnings.append("unrecognized bundle schema — raw view only, nothing inferred")
    return {
        "case_id": doc.get("case_id") if isinstance(doc, dict) else None,
        "sealed_at": None,
        "verdicts": [],
        "findings": [],
        "tool_log": {"present": False, "entry_count": 0, "chain_version": None},
        "audit_trail": {"present": False, "entry_count": 0, "entries_preview": []},
        "integrity": {},
        "extra": {},
    }


_NORMALIZERS = {
    SCHEMA_EBS_V1: _normalize_ebs_v1,
    SCHEMA_AGENT_AUDIT: _normalize_agent_audit,
    SCHEMA_MCP: _normalize_mcp,
    SCHEMA_UNKNOWN: _normalize_unknown,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def normalize(doc: Any, rel_path: str = "") -> dict:
    """Normalize a parsed bundle into the UI's display shape."""
    warnings: list = []
    schema = detect_schema(doc)
    if not isinstance(doc, dict):
        doc = {}
    body = _NORMALIZERS[schema](doc, warnings)
    body.update({
        "schema": schema,
        "rel_path": rel_path,
        "verdict_disagreement": _disagreement(body["verdicts"]),
        "warnings": warnings,
    })
    return body


def load_bundle(path: Path) -> Any:
    """Parse a bundle file. Raises on unreadable/invalid JSON — callers decide
    how to surface that (the index lists such files as unparseable)."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
