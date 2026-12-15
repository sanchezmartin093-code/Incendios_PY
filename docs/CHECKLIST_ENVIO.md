# Checklist de envío

**Revista:** Environmental Modelling & Software (Elsevier)
**Manuscrito:** Decoupling Wildfire Ignition and Propagation in Subtropical Biomes: A Reproducible Machine-Learning Framework for Paraguay
**Versión:** v2.2.0 (2026-12-15, revisión R1)
**Autor:** Martín Sánchez Insfrán

## Archivos

- [x] `dist/submission/manuscrito.docx`
- [x] `dist/submission/material_suplementario.docx`
- [x] `dist/submission/highlights.docx`
- [x] `dist/submission/cover_letter.docx`
- [x] `dist/submission/figuras_maestro.pdf`
- [x] `dist/submission/tablas_maestro.xlsx`
- [x] `dist/submission/figures/` con 15 figuras individuales

## Metadatos

- [x] Título, afiliación, ORCID, e-mail y teléfono sin errores.
- [x] Keywords separadas por puntos medios.
- [x] CRediT antes de Funding.
- [x] Declaración de IA antes de References.
- [x] Funding y competing interests completos.
- [x] Concept DOI de código y datos incluidos.
- [x] Graphical abstract como archivo separado; no numerado en el cuerpo.
- [x] Release de código v2.2.0 disponible en GitHub (revisión R1).
- [x] Asset de datos v2.0.1 disponible en GitHub (`Incendios_PY_data_v2.0.1.zip`, 1.18 GB).
- [ ] Depositar la versión v2.2.0 en Zenodo; los DOI conceptuales de código y datos siguen activos.

## Comprobaciones

- [x] `python3 scripts/70_verificar_envio.py` devuelve `check: OK`.
- [x] `python -m pytest -q tests` devuelve 76 tests.
- [x] `auditoria/HASHES.sha256` verifica sin errores.
- [x] Figura 4 contiene `Ignition` y `Propagation`.
- [x] Ecuaciones del suplemento conservan fracciones y sumatorias.
- [x] Tablas S6, S17 y S28 tienen la nota de precisión poblacional.
- [x] Separadores de miles uniformes con espacio.
- [x] Figuras maestras: 15 páginas y 15 marcadores.
- [x] Figuras individuales: Figure_1–Figure_5 y Figure_S1–Figure_S10.
- [x] Tablas maestras: 65 sheets, including `Index`.
- [x] Table 3 y tablas S6/S8/S27/S28 legibles tras el formateo DOCX.

## Revisión humana pendiente

- [ ] Abrir los DOCX en Microsoft Word y revisar ecuaciones, tablas anchas y saltos de página.
- [ ] Confirmar que el sistema editorial acepta los DOCX y los maestros como archivos complementarios.
- [ ] Depositar la versión v2.2.0 manualmente en Zenodo; el depósito automático no generó un DOI de versión.
