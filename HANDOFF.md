# Sinapsia: guía de relevo

> Para quien continúe el proyecto (persona o Claude Code). Léela junto con `CLAUDE.md` y `docs/DECISIONS.md`: **DECISIONS manda** sobre cualquier otro documento.
> Estado al 8 de diciembre de 2026 (día 8, cierre). El resumen completo y honesto está en `backend/reports/FINAL_REPORT.md`.

## 1. Dónde se quedó

El flujo funciona de punta a punta: PDF o texto → red neuronal propia (`classifier_v2.pt`) → Gemini extrae nodos y relaciones → motor con evidencia verificada → API → app Android. La app se recorrió completa en el emulador contra el backend real (claro y oscuro).

Lo que **no** está bien, para no sorprenderse:

- La red saca F1 macro 0.548 en dominio y 0.512 fuera de dominio contra la revisión humana a ciegas (meta 0.75). Claude y Gemini Flash sacan más en la misma prueba. Dos rondas de mejora (día 8) no pasaron el criterio de +0.02: **no hay v3**.
- El grafo del capítulo 12 con Flash-Lite es 83 % `INVOLVES` y 10 de 12 condiciones quedan sin relación (DECISIONS §7, «Paso de condiciones»).
- Nunca se probó en un celular real ni la extracción con Flash completo (503 y luego cuota agotada el 8 de diciembre).

## 2. Pendientes, en orden

1. **Extracción con Flash** cuando haya cuota (Flash: 20 solicitudes al día): `cd backend; $env:GEMINI_MODEL="gemini-3.5-flash"; python scripts/day4_e2e.py --source tecnm_cap12_residencia` (≈ 8 solicitudes; reescribe `reports/day4/e2e_tecnm_cap12_residencia.md` y el grafo en la base). Compara el reparto de relaciones con el de Lite y decide con el dueño cuál usar en la demo. Para volver al grafo de Lite basta correr el mismo comando con Lite (sale de la caché).
2. **Ensayo en un celular real**, misma red Wi-Fi, siguiendo `docs/DEMO.md` (firewall: puerto 8000 en red privada).
3. **API y versión:** el dueño aprueba la API congelada (`docs/API_CONTRACT.md`) y decide la etiqueta `v1.0`.
4. Mejoras opcionales: partir los ~12 fragmentos de más de 512 tokens (invalida la caché de extracción: hacerlo antes de una corrida final, no después); más etiquetas humanas de train (cientos) para la clase CONDITION.

## 3. Arranque

```powershell
git clone https://github.com/ExportDark/Sinapsia
cd Sinapsia\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # y pon tu GEMINI_API_KEY (pídela a ExportDark; nunca al repo ni a chats)
python scripts\download_sources.py
python scripts\ingest_corpus.py
pytest
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Si PowerShell bloquea la activación: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. Android: ver `README.md` (el JBR de Gradle en la PC del dueño es `Android Studio1\jbr`).

La caché de Gemini (`backend/data/cache/llm/`, versionada) permite reprocesar los documentos ya vistos sin gastar cuota.

## 4. Reglas de trabajo

- **$0:** sin facturación. **DECISIONS.md primero** si cambias una decisión, en el mismo PR.
- Ramas `feature/...` y pull request que revisa ExportDark; Conventional Commits; `ruff` y `pytest` deben pasar (el CI lo verifica). Tras cada commit en `main`, push (sin force).
- **Prohibido en train:** nada fiscal, de logística o de transporte (es la prueba fuera de dominio). Los documentos de prueba nunca entran al entrenamiento.
- La API key nunca va en código, logs, docs ni capturas. `backend/.env` no se sube.
- Desarrollo con Flash-Lite y caché; Flash solo para referencias y la demo.
- Procesos largos (embeddings, entrenamiento): en una ventana aparte de PowerShell.

## 5. Documentos clave

| Archivo | Para qué |
|---|---|
| `CLAUDE.md` | Comandos, estructura y convenciones (Claude Code lo lee solo) |
| `docs/DECISIONS.md` | Todas las decisiones; manda sobre lo demás |
| `backend/reports/FINAL_REPORT.md` | Reporte final: arquitectura, dataset, red, métricas, limitaciones |
| `backend/reports/final/RESULTS.md` | Red / LR / Claude / Flash contra la revisión humana |
| `backend/reports/day7/RESULTS.md`, `day8/RESULTS.md` | Rondas de mejora del clasificador |
| `docs/DEMO.md` | Guion de la demo, plan B y limitaciones |
| `docs/ROADMAP.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `API_CONTRACT.md` | Plan, flujo, datos y API |
| `backend/data/review/REVISION_MANUAL.md` | Revisión humana de la prueba (verdad de referencia) |
| `docs/PRODUCT_SPEC.md` | Especificación original (no se edita) |
