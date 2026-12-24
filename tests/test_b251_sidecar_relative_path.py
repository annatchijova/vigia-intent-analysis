"""B-251: the Mode 1 `.sha256` sidecar must record the bare filename, not
the resolved absolute path.

Firstness (observed): `sha256sum -c` on a sidecar generated on one machine
fails on another, even though the bundle content is byte-identical — only
the recorded path differs, because it baked in the producing machine's
$HOME.

Secondness: `sha256sum -c <file>` resolves the recorded path relative to
the current working directory, not to where the sidecar lives — the
standard convention is to record a bare filename and run the check from
the bundle's directory. Recording the resolved absolute path instead both
breaks that portability and leaks the producing user's username into a
forensic artifact meant to travel between machines.

Thirdness (fix): `vigia_agent.py` now writes `Path(output_path).name`
instead of `str(Path(output_path).resolve())`.
"""
import json
import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestB251SidecarRelativePath:
    def test_sidecar_records_bare_filename_not_absolute_path(self):
        candidates = [
            os.path.join(REPO_ROOT, "cases", "corpus", "VIGIA-BREAK-016.json"),
            os.path.join(REPO_ROOT, "cases", "input", "VIGIA-BREAK-016.json"),
        ]
        case = next((c for c in candidates if os.path.isfile(c)), None)
        if case is None:
            pytest.skip("corpus case not present")
        out = os.path.join(REPO_ROOT, "b251_regression_tmp_bundle.json")
        sidecar = out + ".sha256"
        try:
            proc = subprocess.run(
                [sys.executable, os.path.join(REPO_ROOT, "vigia_agent.py"),
                 "--evidence", case, "--case-id", "VIGIA-BREAK-016",
                 "--output", out],
                capture_output=True, text=True, cwd=REPO_ROOT, timeout=120,
            )
            assert os.path.isfile(sidecar), (
                f"agent produced no .sha256 sidecar: {proc.stderr[-500:]}"
            )
            line = open(sidecar, "r", encoding="utf-8").read().strip()
            digest, recorded_path = line.split(maxsplit=1)
            assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)

            # The regression this pins: no absolute path, no embedded $HOME.
            assert not os.path.isabs(recorded_path), (
                f"sidecar still records an absolute path: {recorded_path!r}"
            )
            assert recorded_path == os.path.basename(out)
            assert os.path.expanduser("~") not in recorded_path

            # The portable contract: `cd` to the bundle's directory, then
            # sha256sum -c against the bare filename, must pass.
            check = subprocess.run(
                ["sha256sum", "-c", os.path.basename(sidecar)],
                capture_output=True, text=True, cwd=REPO_ROOT, timeout=30,
            )
            assert check.returncode == 0, check.stdout + check.stderr

            with open(out, "r", encoding="utf-8") as f:
                bundle = json.load(f)
            assert bundle.get("agent_verdict") in {"MALICE", "SUSPICION", "NOISE", "ABSTAIN"}
        finally:
            for leftover in (out, sidecar, out[:-5] + "_reasoning_trace.json"):
                if os.path.exists(leftover):
                    os.unlink(leftover)
