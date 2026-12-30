AMICUS CURIAE — HACK-BA-2026-001
=================================
Refutation Gate Log — Protocolo de Refutacion Obligatoria (Navaja de Eco / Daubert)

Caso ID       : HACK-BA-2026-001
Preparado por : Agente Autonomo VIGIA (Claude Code / Anthropic, Modo 2)
Complementa a : HACK-BA-2026-001_mode2_report_ES.md (hallazgos completos F-001/F-002/F-003)
Nucleo sellado: HACK-BA-2026-001_bundle.json, sha256
                84020183a707132afdcce6212458a038f7caec957b41f30cd66de67696a762a2
                (agent_verdict SUSPICION, motor_confidence 0.58, posterior 29/50)
Traza Cronos  : 06710c29-63f1-4bad-831d-c1769bd9dd30 (chain_ok=true, 60 entradas),
                transcripcion completa en ~/Desktop/cronos_audit_hackathon-BA_2026-08-09.md

PROPOSITO DE ESTE DOCUMENTO
------------------------------
Segun el "Refutation Protocol Documentation Requirement" (CLAUDE.md de VIGIA),
todo hallazgo candidato que pudiera haber escalado mas alla de SUSPICION hacia
INTENT o MALICE debe tener su gate de refutacion documentado explicitamente,
por separado del hallazgo en si, para que un revisor pueda auditar la decision
de rebaja sin tener que re-derivarla. Este documento es ese registro para
HACK-BA-2026-001. No introduce evidencia nueva; documenta como la evidencia ya
existente (case.json, MANIFEST.md, rules.txt, y la re-verificacion
independiente de esta sesion) fue puesta a prueba contra cada escalada
candidata y por que cada una fue rechazada antes de la emision.

REFUTATION GATE LOG — F-001 (aplicacion selectiva de L78)
--------------------------------------------------------------
Veredicto candidato : MALICE
                       (el score naive/label-blind pre-gate de Modo 1 fue
                       0.85, registrado en el bundle sellado como
                       `naive_score`, apuntando hacia la banda MALICE antes
                       de aplicar el gating Daubert)

Gate aplicado        : Protocolo de Refutacion Obligatoria (Navaja de Eco)
                       + Gate de Ocultamiento Daubert

Regla del gate       : Segun la escala de veredictos de VIGIA, MALICE
                       requiere OCULTAMIENTO ACTIVO de la intencion — el
                       actor ocultando que esta ocultando. La evidencia debe
                       mostrar anti-forense (borrado de logs, manipulacion de
                       timestamps, enmascaramiento, montaje de bandera
                       falsa), no meramente una inconsistencia entre dos
                       aplicaciones de una regla.

Paso 1 — Hipotesis benigna: El Sponsor conserva discrecion exclusiva
documentada sobre la reclasificacion Beginner/Open y explicitamente "no esta
obligado a verificar ninguna atestacion" (rules.txt, L108-109). Bajo esta
hipotesis, la no aplicacion de L78 sobre witness-fitness y m402 refleja la
dependencia de auto-atestaciones no verificadas al momento de la inscripcion
— una eleccion operativa permitida por las reglas — no selectividad
deliberada contra equipos especificos.

Paso 2 — Prueba contra la evidencia completa:
  - Explica la hipotesis benigna que el criterio HERMANO se haya verificado
    (A7, gate de compilacion) mientras que el criterio de licencia no?
    Parcialmente: L146 describe el gate de compilacion como productor de
    "descalificacion automatica," consistente con un chequeo automatizado
    tipo CI, mientras que no hay evidencia de un mecanismo automatizado de
    deteccion de licencia en rutas no-raiz. Una asimetria de herramientas es
    una explicacion parcial plausible.
  - Explica por que A6 muestra que los organizadores PODIAN y SI aplicaron
    la elegibilidad manualmente, sobre un criterio distinto (categoria
    Beginner/Open), al equipo reportante? Con menos claridad — se demostro
    capacidad de aplicacion sobre un criterio y un equipo, lo cual va en
    contra de "los organizadores carecian del aparato para verificar
    elegibilidad en absoluto". Sin embargo, no establece que el MISMO
    aparato se haya retenido deliberadamente y de forma especifica del
    criterio de licencia para ganadores especificos.
  - Se oculta algun hecho publico? No. A1, A2, A3 son todos estado PUBLICO
    de GitHub, re-hasheados de forma independiente bit a bit en esta sesion:
    witness-fitness.bundle=1036f6cf..., m402.bundle=20f173ed...,
    adepe.bundle=92d59af3.... Ningun actor oculto nada en ningun momento.
  - Encuentra `detect_eco_overinterpretation` un patron de evidencia puesta
    en escena o fabricada (lo cual seria en si mismo una senal consistente
    con MALICE — evidencia "demasiado limpia")? No: veredicto
    NORMAL_DISTRIBUTION, obvious_ratio 0.0.
  - Existe un control conforme que refute "la regla nunca se verifico para
    nadie"? Si: adepe (A3) cumple sustantivamente (Apache-2.0 presente en
    contract/LICENSE), demostrando que el pool elegible fue juzgado por
    merito para al menos un ganador.

Paso 3 — Campo devil_advocate: Poblado y verificado (case.json,
pre-existente; re-testeado aqui). Sobrevive la prueba anterior solo de forma
parcial — no explica por completo la asimetria de A6/A7 — pero es lo
suficientemente fuerte como para que el ocultamiento no pueda establecerse.
La explicacion benigna no queda probada, pero tampoco refutada; bajo el Gate
de Ocultamiento Daubert, el empate se resuelve hacia el veredicto MAS BAJO.

Resultado del gate   : Candidato RECHAZADO antes de la emision.
                       - Todos los hechos hasheados y publicos; nada oculto.
                       - Sin patron de fabricacion/puesta en escena
                         detectado.
                       - Una postura de baja verificacion permitida por las
                         reglas (discrecion del Sponsor, sin obligacion de
                         verificar atestaciones) sigue siendo una
                         explicacion vigente y no excluida para al menos
                         parte de la asimetria.
                       - Un control conforme (adepe) demuestra que hubo
                         juicio por merito para entradas elegibles.
                       Emitido como SUSPICION, no MALICE.

Nota forense         : Auto-correccion arquitectonica, ejecutada via
                       `validate_and_correct_analysis` antes de finalizar
                       este gate log: `correction_applied=false` — el
                       analisis a nivel SUSPICION ya era solido y no requirio
                       revision por parte del paso de auto-correccion. Ningun
                       veredicto incorrecto se sello en ningun momento; este
                       es el gate interceptando un candidato ANTES de la
                       emision, exactamente como esta disenado el motor
                       determinista de Modo 1 (produjo de forma independiente
                       el mismo veredicto SUSPICION a partir de
                       `naive_score=0.85` via su propio gating), y como se
                       reproduce de forma independiente aqui en Modo 2
                       mediante una investigacion tool-driven asistida por
                       LLM.

REFUTATION GATE LOG — Kappa (equipo Jaimeros, candidata violacion L153)
----------------------------------------------------------------------------
Hallazgo candidato  : Una tercera violacion de elegibilidad — L153 (topic
                       obligatorio midnightntwrk en GitHub) — basada en la
                       ausencia actual (2026-08-09) de Kappa del conjunto de
                       repos que llevan ese topic.

Gate aplicado        : Gate de Verificabilidad Temporal (una aplicacion
                       especifica del caso del Protocolo de Refutacion
                       Obligatoria a evidencia de estado publico sensible al
                       tiempo: una instantanea tomada DESPUES del evento no
                       puede, por si sola, caracterizar el estado DURANTE el
                       evento).

Regla del gate       : Una observacion ACTUAL establece un estado PASADO
                       (durante el evento) solo si se excluyen explicaciones
                       alternativas para el cambio entre ambos puntos en el
                       tiempo.

Paso 1 — Hipotesis benignas (tres, no mutuamente excluyentes):
  (a) El topic midnightntwrk estuvo presente durante el periodo del
      concurso (7-8 de agosto) y fue REMOVIDO despues.
  (b) El repositorio estuvo PUBLICO durante el 7-8 de agosto, como se
      requiere, y se puso PRIVADO despues (consistente con que el repo
      aparezca actualmente inubicable).
  (c) El repositorio fue RENOMBRADO despues del evento, por lo que la
      identidad original del repo no es encontrable bajo el nombre
      esperado.

Paso 2 — Prueba contra la evidencia: El unico hecho observado es la
ausencia ACTUAL de Kappa del conjunto etiquetado y publicamente ubicable
(establecido mediante la propia grabacion de pantalla del reportante del
conjunto etiquetado completo mas una busqueda independiente por topic, segun
CASE-ARTIFACTS.md A5). No existe en este conjunto de evidencia ninguna
instantanea de archivo independiente del estado del repositorio de Kappa
durante el 7-8 de agosto. Ninguna de (a), (b) o (c) puede excluirse con la
evidencia disponible; cada una produciria la observacion actual identica.

Resultado del gate   : Candidato RECHAZADO antes de la emision — no porque
                       sea falso, sino porque es NO VERIFICABLE con la
                       evidencia disponible. Disposicion: ABSTAIN. Kappa
                       queda excluido por completo de la base evidenciaria
                       de SUSPICION: no se cuenta como violacion confirmada,
                       no se cuenta como cumplimiento. Su inubicabilidad se
                       registra solo como una observacion de transparencia
                       no resuelta.

Nota forense         : El propio expediente del reportante (CASE-ARTIFACTS.md,
                       seccion "A5 — refutacion obligatoria y disposicion")
                       ya habia llegado exactamente a esta disposicion antes
                       de que comenzara esta sesion de Modo 2. Esta
                       investigacion re-derivo de forma independiente el
                       mismo ABSTAIN mediante la misma cadena de
                       razonamiento — en si misma una forma de corroboracion
                       metodologica: dos aplicaciones independientes del
                       Protocolo de Refutacion (la del reportante propia, y
                       la de VIGIA) convergen en la misma disposicion
                       conservadora.

TABLA RESUMEN
----------------
| Escalada candidata | Gate | Resultado | Disposicion final |
|---|---|---|---|
| SUSPICION -> MALICE (F-001, brecha de licencia A1/A2) | Gate de Ocultamiento Daubert | RECHAZADO — ocultamiento no establecido | SUSPICION |
| NOISE/sin-violacion (L153, Kappa) | Gate de Verificabilidad Temporal | RECHAZADO — no se puede confirmar el estado durante el evento | ABSTAIN |

NOTA DE CIERRE
-----------------
Rebajar un hallazgo candidato a MALICE hacia SUSPICION, y rebajar un hallazgo
candidato a violacion-confirmada hacia ABSTAIN, son ambos el Protocolo de
Refutacion funcionando correctamente (CLAUDE.md de VIGIA, Protocolo de
Refutacion Obligatoria, Paso 4: "Rebajar no es un fracaso"). Ninguna de las
dos rebajas debilita el hallazgo central, corroborado de forma independiente,
de que un criterio de elegibilidad obligatorio, conocido y trivialmente
verificable (L78) se aplico a al menos dos ganadores de forma inconsistente
con la manera en que los organizadores demostrablemente aplicaron su criterio
hermano (L146-147, via A7) y un criterio de elegibilidad completamente
distinto (categoria Beginner/Open, via A6). Ese hallazgo se mantiene en
SUSPICION, coincidiendo exactamente con el veredicto sellado de Modo 1.
