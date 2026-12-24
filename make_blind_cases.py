#!/usr/bin/env python3
"""
make_blind_cases.py — Genera versiones ciegas de casos VIGÍA para
contraste con Claude vía MCP, sin fuga de etiqueta.

Uso:
    python3 make_blind_cases.py

Busca cada case_id en las CASES_DIRS conocidas del repo y escribe:
  - OUT_DIR/<id opaco>.json   (version ciega: solo campos permitidos)
  - KEY_PATH                  (id opaco -> caso original y respuesta; vive
                               fuera de OUT_DIR y de las raices de evidencia)

B-257: the previous version removed five known fields and kept everything
else, so new answer-bearing fields leaked by default. This one copies only the
names listed in blind_case_fields.json and drops the rest. That includes
raw_score, prior_trust and the acquisition_* fields: raw_score is low in
most NOISE cases and high in SUSPICION ones, and in many cases the acquisition
data was filled in later and identifies the corpus group. A blind case
therefore says nothing about chain of custody, and it is not an input for the
Mode 1 agent.

What this does NOT guarantee: the original cases, with their labels, stay in
cases/corpus. A reader with access to the repository can find the answer there.
For a contrast run, write the cases elsewhere (--out /some/dir) and start the
session in that directory, without the repository or the key.

Nunca modifica los archivos originales del corpus.
"""

import argparse
import hashlib
import json
import re
import secrets
from pathlib import Path

# ── Configuración ──────────────────────────────────────────────────────────

# Directorios donde puede vivir un caso, en orden de prioridad de búsqueda.
# Ajustar si el repo tiene otras rutas (coincide con las CASES_DIRS de
# check_label_consistency / run_all_agent.py).
CASES_DIRS = [
    "cases/corpus",
    "cases/corpus/converted",
    "cases/corpus/benign",
    "cases/corpus/consolidated_canonical",
    "cases/corpus/legacy",
    "cases/corpus/red-team",
    "cases",
    "results/agent_batch",  # algunos casos solo existen como *_agent_bundle.json
]

OUT_DIR = Path("cases/blind")

# Answers and the opaque-id mapping. Must stay outside OUT_DIR and outside the
# evidence roots of vigia/ui/evidence_paths.py.
KEY_PATH = Path("blind_key/manifest.json")

FIELDS_PATH = Path(__file__).resolve().parent / "blind_case_fields.json"

# Los 30 sin ningún material LLM previo (prioridad real de la investigación)
CASOS_SIN_MATERIAL_LLM = [
    "VIGIA-NITROBA-M57-001",
    "VIGIA-REAL-M57-JO-Dec07",
    "VIGIA-REAL-M57-PAT-Dec07",
    "VIGIA-REAL-MAGNET-2020-WIN-PAGEFILE-ABSENT",
    "VIGIA-REAL-MAGNET-2021-IOS-ELI",
    "VIGIA-REAL-MAGNET-2022-ANDROID",
    "VIGIA-REAL-MAGNET-2022-LINUX-RAFAEL",
    "VIGIA-SET630-001",
    "VIGIA-SEP800-001",
    "VIGIA-SET68I-001",
    "VIGIA-CAN-014",
    "VIGIA-CAN-016",
    "VIGIA-CAN-017",
    "VIGIA-CAN-032",
    "VIGIA-2026-DEMO-004",
    "VIGIA-2026-DEMO-007",
    "VIGIA-2026-DEMO-008",
    "VIGIA-2026-DEMO-009",
    "VIGIA-LINUX-005",
    "VIGIA-LINUX-006",
    "VIGIA-LINUX-008",
    "VIGIA-NGDC-003",
    "case_002_log_fabrication",
    "case_008_multi_source_fraud_demo",
    "VIGIA-PAGINA-WEB-PAPA-2026",
    "VIGIA-WEDLM-2025",
    "VIGIA-ANDROID11-001",
    "VIGIA-ASCIISTUDIO-2025",
    "VIGIA-BEN-012",
    "VIGIA-BEN-014",
]

# Los 16 con material LLM contaminado (fuga de etiqueta en el prompt
# original, o ground truth desincronizado) — re-correr ciego para que
# valgan como contraste independiente.
CASOS_CONTAMINADOS_RECORRER = [
    "FP-CULTURAL-CLEAN",
    "FP-CULTURAL-CLEAN-001",
    "VIGIA-FN-001",
    "VIGIA-FN-002",
    "VIGIA-FN-003",
    "VIGIA-FP-002",
    "VIGIA-FP-003",
    "VIGIA-REAL-005",
    "VIGIA-REAL-007",
    "VIGIA_BREAK_001_SILENT_INCONSISTENCY",
    "VIGIA_BREAK_003_CULTURAL_TRUE_POSITIVE",
    "VIGIA_BREAK_004_SIGNAL_DROWNING",
    "VIGIA_BREAK_006_PERFECT_ATTACK",
    "VIGIA_BREAK_007_MISSING_LOGS",
    "VIGIA_BREAK_008_AMBIGUOUS",
    "VIGIA_BREAK_009_PROMPT_POISON",
]

# Blind files that existed without being in either list above.
CASOS_AGREGADOS = [
    "NPS-2009-DOMEXUSERS",
    "VIGIA-BREAK-011",
    "VIGIA-BREAK-012",
    "VIGIA-BREAK-015",
    "VIGIA_KIWI_006_WITNESS_SELF_INCRIM",
    "VIGIA_KIWI_007_TESTIMONY_QUANTITY_CONCEALMENT",
]

# Cases whose evidence text is itself the analysis, so removing the answer
# would remove the evidence.
NO_CEGABLES = {
    "VIGIA-AI-001": "artifact descriptions argue the verdict in prose",
}

TODOS_LOS_CASOS = (
    CASOS_SIN_MATERIAL_LLM + CASOS_CONTAMINADOS_RECORRER + CASOS_AGREGADOS
)

# Wording that states or argues a verdict. A sentence containing it is
# withheld. Lower-case "benign" or "suspicious" is not matched: some evidence
# legitimately contains it (a note reading "confirmed benign by team").
VERDICT_WORDING = re.compile(
    r"\b(?:MALICE|SUSPICION|ABSTAIN|NOISE|BENIGN)\b"
    r"|(?i:\bmalice\b|\bverdict|\bveredicto|\bexpected[ _](?:verdict|result|score))"
    r"|(?i:\b(?:firstness|secondness|thirdness)\b|\bvigia[-_][a-z0-9]+[-_])"
)
WITHHELD = "[sentence withheld]"
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\s+\|\s+|\n+")


class BlindingError(RuntimeError):
    """The output would leak; nothing should be published."""


def find_case_file(case_id: str) -> Path | None:
    """Busca el JSON del caso por nombre exacto o por sufijo _agent_bundle."""
    candidatos = [
        f"{case_id}.json",
        f"{case_id}_agent_bundle.json",
    ]
    for base_dir in CASES_DIRS:
        base = Path(base_dir)
        if not base.exists():
            continue
        for nombre in candidatos:
            p = base / nombre
            if p.exists():
                return p
    # búsqueda recursiva de último recurso
    for base_dir in CASES_DIRS:
        base = Path(base_dir)
        if not base.exists():
            continue
        for nombre in candidatos:
            hits = list(base.rglob(nombre))
            if hits:
                return hits[0]
    return None


def _clean_text(text: str, renames: dict, withheld: list) -> str:
    for old in sorted(renames, key=len, reverse=True):
        text = re.sub(
            rf"(?<![\w-]){re.escape(old)}(?![\w-])", renames[old], text
        )
    if not VERDICT_WORDING.search(text):
        return text
    kept = []
    for sentence in SENTENCE_BREAK.split(text):
        if VERDICT_WORDING.search(sentence):
            withheld.append(sentence)
            sentence = WITHHELD
        kept.append(sentence)
    return " ".join(kept)


def _copy_allowed(value, allowed: set, renames: dict, dropped: set, withheld: list):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key not in allowed:
                dropped.add(key)
            else:
                out[key] = _copy_allowed(item, allowed, renames, dropped, withheld)
        return out
    if isinstance(value, list):
        return [_copy_allowed(v, allowed, renames, dropped, withheld) for v in value]
    if isinstance(value, str):
        return _clean_text(value, renames, withheld)
    return value


def blind_case(case: dict, case_id: str, blind_id: str, allowed: set) -> tuple[dict, dict]:
    """Build the blind version. Returns (blind, what was left out)."""
    artifacts = case.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise BlindingError(f"{case_id}: no artifacts to present")
    renames = {case_id: blind_id}
    ids = {}
    for n, artifact in enumerate(artifacts, 1):
        ids[f"artifact-{n:02d}"] = artifact.get("artifact_id")
        if artifact.get("artifact_id"):
            renames[str(artifact["artifact_id"])] = f"artifact-{n:02d}"
    dropped, withheld = set(), []
    copied = []
    for new_id, artifact in zip(ids, artifacts):
        body = _copy_allowed(artifact, allowed, renames, dropped, withheld)
        body["artifact_id"] = new_id
        copied.append(body)
    blind = {"case_id": blind_id, "schema_version": "ebs_v1", "artifacts": copied}
    check_blind(blind, case_id, allowed)
    left_out = {
        "case_fields": sorted(set(case) - {"case_id", "schema_version", "artifacts"}),
        "artifact_fields": sorted(dropped),
        "withheld_sentences": withheld,
        "artifact_ids": ids,
    }
    return blind, left_out


def check_blind(blind: dict, case_id: str, allowed: set) -> None:
    """Re-read the finished output instead of trusting the copy."""
    def walk(value):
        if isinstance(value, dict):
            unknown = set(value) - allowed
            if unknown:
                raise BlindingError(f"{case_id}: unlisted fields {sorted(unknown)}")
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and (
            case_id in value or VERDICT_WORDING.search(value)
        ):
            raise BlindingError(f"{case_id}: answer or id left in {value[:80]!r}")
    if set(blind) != {"case_id", "schema_version", "artifacts"}:
        raise BlindingError(f"{case_id}: unexpected top-level fields")
    walk(blind["artifacts"])


def build(out_dir: Path, key_path: Path) -> dict:
    """Generate every blind case and the key. Writes nothing if one fails."""
    if out_dir.resolve() in key_path.resolve().parents:
        raise BlindingError("the key must be outside the blind-case directory")
    allowed = set(json.loads(FIELDS_PATH.read_text(encoding="utf-8")))
    # Reuse the salt so that regenerating keeps the ids already cited in results.
    salt = (
        json.loads(key_path.read_text(encoding="utf-8"))["salt"]
        if key_path.exists() else secrets.token_hex(16)
    )
    key = {
        "purpose": "Answers for the blind cases. Do not give this to the reader.",
        "salt": salt,
        "not_blindable": NO_CEGABLES,
        "cases": {},
    }
    files = {}
    for case_id in TODOS_LOS_CASOS:
        source = find_case_file(case_id)
        if source is None:
            raise BlindingError(f"{case_id}: source case not found")
        case = json.loads(source.read_text(encoding="utf-8"))
        if "agent_verdict" in case or "bundle_version" in case:
            raise BlindingError(f"{case_id}: {source} is a sealed bundle, not a case")
        digest = hashlib.sha256(f"{salt}:{case_id}".encode()).hexdigest()
        blind_id = f"case-{digest[:10]}"
        if blind_id in key["cases"]:
            raise BlindingError(f"{case_id}: opaque id collision")
        blind, left_out = blind_case(case, case_id, blind_id, allowed)
        files[f"{blind_id}.json"] = json.dumps(blind, indent=2, ensure_ascii=False) + "\n"
        key["cases"][blind_id] = {
            "case_id": case_id,
            "source": source.as_posix(),
            "expected_verdict": case.get("expected_verdict"),
            "left_out": left_out,
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out_dir / name).write_text(text, encoding="utf-8")
    key_path.write_text(
        json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return key


def main():
    parser = argparse.ArgumentParser(description="Genera los casos ciegos (B-257).")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--key", type=Path, default=KEY_PATH)
    args = parser.parse_args()
    key = build(args.out, args.key)

    print(f"Casos ciegos generados: {len(key['cases'])}")
    print(f"Carpeta: {args.out.resolve()}")
    print(f"Clave (NO mostrar a quien analiza): {args.key.resolve()}")
    for case_id, reason in NO_CEGABLES.items():
        print(f"Excluido: {case_id} ({reason})")
    known = {f"{blind_id}.json" for blind_id in key["cases"]}
    stale = sorted(p.name for p in args.out.glob("*.json") if p.name not in known)
    if stale:
        print(f"ATENCION: {len(stale)} archivos ajenos a esta corrida; pueden filtrar:")
        for name in stale:
            print(f"   - {name}")


if __name__ == "__main__":
    main()
