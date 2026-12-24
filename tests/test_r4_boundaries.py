"""
Test Round 4 — boundary conditions del scorer.

Origen: scripts/redteam_round4_boundaries.py + docs/vigia-before/docs/REDTEAM_ROUND4_BOUNDARIES.md.

Cubre los fixes implementados:
  R4-1  best-prefix decay O(n^2) -> O(n) (bit-identico; candidatos {1,2,3,4,n}).
  R4-4  caso None / no-dict -> ERROR limpio, sin crash.
Y guarda de robustez de los boundaries (0 artefactos, artefacto vacio,
malformados) — que ya estaban protegidos y NO deben regresionar.
"""

import time

from vigia_scorer import _vigia_score


def _art(i, etype="log_entry", raw=0.85, prior=0.85):
    return {
        "artifact_id": f"A{i}", "evidence_type": etype, "raw_score": raw,
        "prior_trust": prior, "source_tool": f"t{i}", "description": f"a{i}",
        "timestamp": f"2026-01-01T10:00:{i % 60:02d}Z",
        "provenance_chain": ["acq"], "metadata": {},
    }


class TestR44NonDictCase:
    def test_none_case_returns_error_not_crash(self):
        r = _vigia_score(None)
        assert r["verdict"] == "ERROR", r

    def test_non_dict_case_returns_error(self):
        for bad in ("string", 123, [1, 2, 3], 3.14, True):
            r = _vigia_score(bad)
            assert r["verdict"] == "ERROR", f"{bad!r} -> {r}"


class TestZeroAndEmpty:
    def test_zero_artifacts_is_error(self):
        assert _vigia_score({"case_id": "z", "artifacts": []})["verdict"] == "ERROR"

    def test_empty_dict_case(self):
        assert _vigia_score({})["verdict"] == "ERROR"

    def test_artifacts_none(self):
        assert _vigia_score({"artifacts": None})["verdict"] == "ERROR"

    def test_temporal_violations_none(self):
        # B-205: the B-171/B-172 field scans run before the degenerate-input
        # ERROR guard — a None field must not crash them.
        r = _vigia_score({"artifacts": [{}], "temporal_violations": None})
        assert 0.0 <= r["score"] <= 0.99

    def test_single_empty_artifact_no_crash(self):
        r = _vigia_score({"artifacts": [{}]})
        assert 0.0 <= r["score"] <= 0.99


class TestMalformedArtifactsShielded:
    def test_finite_math_and_type_shields(self):
        cases = [
            {"evidence_type": "log_entry", "raw_score": None},
            {"evidence_type": "log_entry", "raw_score": "high"},
            {"evidence_type": "log_entry", "raw_score": float("inf")},
            {"evidence_type": "log_entry", "raw_score": float("nan")},
            {"evidence_type": None, "raw_score": 0.9},
            {"evidence_type": 123, "raw_score": 0.9},
            {"evidence_type": "log_entry", "raw_score": 0.9, "provenance_chain": "nope"},
            {"evidence_type": "log_entry", "raw_score": 0.9, "prior_trust": -5},
        ]
        for c in cases:
            r = _vigia_score({"artifacts": [c]})
            assert "verdict" in r and 0.0 <= r.get("score", 0.0) <= 0.99, (c, r)


class TestR41BestPrefixBitIdentical:
    """R4-1: la optimizacion O(n) del best-prefix debe dar los MISMOS scores
    que se snapshotearon con la implementacion O(n^2) verificada."""
    # Snapshots re-capturados 2026-07-09 post-R4-3: el pipeline ahora aplica
    # decay geometrico de cola por sub-banda (log_entry -> D1a, r=0.5) DESPUES
    # de la etapa 1, asi que el output pineado incluye ambas etapas. La
    # bit-identidad de la etapa 1 (R4-1) sigue verificada: neutralizando solo
    # la cola (classify_domain_subband -> banda UNKNOWN) se recuperan exactos
    # los snapshots pre-R4-3 {10: 0.3393, 50: 0.8741, 100: 0.9842}. La
    # convergencia 50 -> 100 (mismo score) es la asintota de la cola
    # geometrica: un flood de un solo tipo ya no crece sin limite
    # (docs/vigia-before/docs/BASELINE_TRIPLE_CASTIGO.md). Si cambian, regresiono la etapa 1
    # (R4-1) o la saturacion (R4-3).
    # Updated 0.1861/0.1866/0.1866 -> 0.1862/0.1867/0.1867 by the
    # float-elimination fix (CLAUDE.md §5.2 / deterministic-core skill): the
    # legacy chain called round(float(x), n) at every stage (_dround), so
    # each stage's binary-float representation error compounded; for this
    # family of inputs the accumulated error consistently sat on the wrong
    # side of the final 4-decimal rounding boundary (+0.0001 for all three
    # n, same direction — a uniform bias, not noise). Verified independently
    # against exact Fraction/Decimal arithmetic (same formula, computed by
    # hand outside both implementations) before updating — see the
    # fraction_gate.py corpus diff from this change (22/202 cases, all
    # +/-0.0001, zero verdict/boost/penalty changes) for the same signature
    # corpus-wide. The 50->100 asymptotic-convergence invariant this test
    # protects (R4-3 tail decay) still holds (0.1867 == 0.1867); only the
    # absolute value shifted by the fix.
    EXPECTED = {10: 0.1862, 50: 0.1867, 100: 0.1867}

    def test_same_type_flood_scores_match_snapshot(self):
        for n, exp in self.EXPECTED.items():
            r = _vigia_score({"case_id": f"f{n}",
                              "artifacts": [_art(i, "log_entry", 0.85) for i in range(n)]})
            assert r["score"] == exp, f"n={n}: {r['score']} != {exp}"

    def test_score_stays_bounded_and_deterministic(self):
        a = [_art(i, "log_entry", 0.85) for i in range(300)]
        r1 = _vigia_score({"artifacts": a})
        r2 = _vigia_score({"artifacts": [_art(i, "log_entry", 0.85) for i in range(300)]})
        assert r1["score"] == r2["score"]
        assert 0.0 <= r1["score"] <= 0.99

    @staticmethod
    def _art_isolated(i, etype="log_entry", raw=0.85, prior=0.85):
        """Variante de _art() SOLO para el guard de timing de abajo — NO usar
        en tests de score (rompe los snapshots bit-identical de arriba, que
        dependen de la degradacion de base_trust por metadata de adquisicion
        ausente via el _art() de modulo).

        CI investigation (2026-07-10): perfilado con cProfile mostro que
        _art() (metadata={}) hace que CADA Artifact dispare 2 escrituras de
        auditoria NIST SP 800-86 (ACQUISITION_METADATA_MISSING_CRITICAL +
        _WARNING, caie.py:733-828) via audit_logger.log_block ->
        security.py:_write_entry -> posix.fsync(). Ese fsync() dominaba
        70-95% del wall-clock medido (1.44s de 2.00s a n=700; 3.35s de
        4.58s a n=1400) — el test media latencia de syscall de disco, NO
        la complejidad del best-prefix decay que dice guardar. fsync() en
        storage efimero de CI (ubuntu-latest, GH-hosted) tiene latencia de
        cola variable e impredecible por causas ajenas a carga de CPU —
        reproducido: 10x aislado + 10x bajo estres de CPU (oversubscripcion
        8x en 2 CPUs via taskset) NUNCA superaron ratio 2.5; la falla de CI
        fue ratio 4.62 (t1=0.86 t2=3.98) — inexplicable por contencion de
        CPU (que escala t1 y t2 proporcionalmente), consistente con
        variacion de latencia de fsync no relacionada a CPU.

        Fix (test-only, scorer intacto): metadata de adquisicion completa
        evita el path de auditoria; ver tambien el cambio de n abajo."""
        return {
            "artifact_id": f"A{i}", "evidence_type": etype, "raw_score": raw,
            "prior_trust": prior, "source_tool": f"t{i}", "description": f"a{i}",
            "timestamp": f"2026-01-01T10:00:{i % 60:02d}Z",
            "provenance_chain": ["acq"],
            "metadata": {
                "acquisition_tool": "dd", "acquisition_hash": f"sha256:{i:064x}",
                "acquisition_timestamp": "2026-01-01T09:00:00Z",
                "examiner_id": "test", "write_blocker_used": True,
            },
        }

    def test_best_prefix_component_is_subquadratic(self):
        """Guarda de regresion del O(n^2): el TIEMPO del scoring de un flood de
        un solo tipo debe crecer de forma ~lineal, no cuadratica. Se compara el
        costo incremental n vs 2n.

        n1/n2 elegidos por debajo de _MAX_ARTIFACTS (caie.py:502, =1000): el
        test original (700/1400) cruzaba ese umbral DoS entre las dos
        mediciones, asi que a n=1400 ademas se rechazaban 400 artefactos con
        SU PROPIA escritura de auditoria (CAIE_ARTIFACT_LIMIT,
        caie.py:1099-1108) — codigo CUALITATIVAMENTE distinto ejecutado solo
        en t2, no comparable con t1. Con ambos n del mismo lado del umbral,
        las dos mediciones ejercitan el mismo camino de codigo (ver
        docstring de _art_isolated arriba para el detalle completo).

        ESTIMADOR: minimo de N muestras, no una muestra unica (2026-08-01).
        La version previa media t1 y t2 una sola vez y fallaba de forma
        intermitente en CI. Ultimo caso: ratio 4.15 (t1=0.05s t2=0.21s), que
        a simple vista es la firma cuadratica exacta (n x2 -> t x4) y por eso
        merecio medirse antes de tocar nada. Medido 10 veces en maquina
        ociosa: mediana 2.30, min 1.74, max 3.02. El escalado REAL es
        sub-cuadratico, pero el maximo ya rozaba el umbral de 3.0 sin ninguna
        regresion presente — el test oscilaba en vez de detectar.

        El minimo es el estimador correcto para tiempos: el ruido (GC,
        planificador, latencia de fsync) solo puede SUMAR tiempo, nunca
        restarlo, asi que la muestra mas rapida es la mas cercana al costo
        real. Medido: con 1 muestra la dispersion del ratio es 0.29; con 3
        baja a 0.12 y se centra en ~2.19; con 5 no mejora mas. De ahi N=3.

        El umbral 3.0 se mantiene y ahora SI discrimina: estimacion ~2.19
        frente a 4.0 de un O(n^2) real, con el umbral entre medias. Coste
        anadido: ~0.6s.

        Validado bajo carga: con 6 procesos en bucle sobre 4 CPUs (2.5x de
        sobresuscripcion sostenida, mas duro que un runner compartido tipico)
        el ratio se mantuvo en 2.03-2.51 y el test paso 5 de 5.

        Se descarto POR MEDICION agrandar el brazo de palanca (n1=250, n2=750,
        donde lineal=3x y cuadratico=9x separan mas): con n1 mas pequeno su
        tiempo absoluto encoge y el ruido domina el DENOMINADOR del ratio.
        Bajo el mismo estres dio 3.16-5.60 — peor, no mejor. Los n actuales
        se mantienen tambien por la razon documentada arriba: ambos deben
        quedar del mismo lado de _MAX_ARTIFACTS.

        Si este test vuelve a fallar, el mensaje incluye TODAS las muestras.
        Un ratio ~4 con muestras consistentes es una regresion real; muestras
        dispares son ruido del runner y lo que hay que revisar es N."""
        def t(n):
            arts = [self._art_isolated(i) for i in range(n)]
            t0 = time.perf_counter()
            _vigia_score({"artifacts": arts})
            return time.perf_counter() - t0

        t(200)  # warmup (CAIE import / caches)

        _N = 3
        s1, s2 = [], []
        for _ in range(_N):
            # Intercaladas a proposito: si el runner se degrada a mitad del
            # test, el sesgo se reparte entre ambos tamanos en vez de caer
            # entero sobre el segundo.
            s1.append(t(400))
            s2.append(t(800))

        t1, t2 = min(s1), min(s2)
        # x4 seria cuadratico puro; exigimos < x3 (holgado por el costo lineal
        # de CAIE que domina y no crece cuadraticamente).
        assert t2 < t1 * 3.0, (
            f"crecimiento super-lineal sospechoso: {t1:.3f}s -> {t2:.3f}s "
            f"(ratio {t2 / t1:.2f}, umbral 3.0)\n"
            f"  muestras n=400: {[f'{x:.3f}' for x in s1]}\n"
            f"  muestras n=800: {[f'{x:.3f}' for x in s2]}\n"
            f"  ratio ~4 con muestras consistentes = regresion O(n^2) real; "
            f"muestras dispares = ruido del runner."
        )
