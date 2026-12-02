# Cómo contribuir a Sinapsia

## Flujo de trabajo

- **ExportDark** (dueño del repo) trabaja directo en `main`.
- **Los compañeros** nunca hacen push a `main`: crean una rama `feature/<tema-corto>` (o `fix/...`, `docs/...`) y abren un **pull request** que ExportDark revisa.

```bash
git switch main && git pull
git switch -c feature/mi-cambio
# ... trabajar, commitear ...
git push -u origin feature/mi-cambio   # y abre el PR en GitHub
```

- Nunca `git push --force` (a nadie, en ninguna rama compartida).
- Un PR = un cambio con un propósito claro; descríbelo y enlaza la sección de `DECISIONS.md` si aplica.

## Commits

Usamos [Conventional Commits](https://www.conventionalcommits.org/es/): `tipo(ámbito): resumen en imperativo`.

```
feat(ingestion): trim list introductions at clause boundaries
fix(llm): retry ids the model skipped
docs: record source changes
test(noise): cover list units
chore(ci): pin ruff version
```

Tipos habituales: `feat`, `fix`, `docs`, `test`, `refactor`, `style`, `chore`, `ci`. **Código, identificadores y commits en inglés; documentación y textos de la app en español.**

## Antes de abrir un PR

Desde `backend/`, con el entorno activo, todo en verde:

```powershell
ruff check .
ruff format --check .
pytest
```

Instala los hooks una vez con `pre-commit install` para que ruff corra solo en cada commit. CI repite estas comprobaciones en cada push y pull request; un PR en rojo no se revisa.

Los tests **no pueden necesitar API key ni internet**: lo que toca Gemini se prueba con un `LLMProvider` falso. Un test que llame a la API real debe llevar `@pytest.mark.integration` (se salta por defecto).

## API key de Gemini

El proyecto usa la cuenta de Gemini de ExportDark.

- ExportDark le da a cada colaborador **una key personal** de su proyecto, por **mensaje privado**.
- La key va **solo** en tu `backend/.env` (que está en `.gitignore`). **Nunca** en el repo, en commits, en chats de grupo, en issues ni en capturas de pantalla.
- Si alguien expone una key, avisa de inmediato: ExportDark la **revoca** y entrega otra.
- Antes de commitear revisa `git status` y `git diff --staged`: `backend/.env` no debe aparecer.
- Todas las llamadas a Gemini pasan por la caché en disco y el límite de RPM (`GEMINI_RPM`); no los saltes.

## Decisiones: `DECISIONS.md` manda

[`docs/DECISIONS.md`](docs/DECISIONS.md) tiene prioridad sobre `docs/PRODUCT_SPEC.md` (que no se edita). Léelo antes de tocar algo no trivial.

- Si algo no está decidido, no lo inventes: propón y pregunta.
- **Cualquier cambio de decisión se propone en el PR actualizando `DECISIONS.md` primero**, y después los derivados que toquen (`ARCHITECTURE`, `DATA_MODEL`, `API_CONTRACT`, `ROADMAP`), el código y los tests.
- Marca en `docs/ROADMAP.md` lo que termines.

## Convenciones del proyecto

- Toda salida del LLM se valida con Pydantic; todo lo generado por IA entra como `PROPOSED`.
- Semillas fijas (`settings.seed`) en todo lo de ML.
- No crear módulos que el MVP no use.
- Prohibido generar sintéticos de logística, paquetería, transporte de carga o fiscal (dominio reservado para la prueba fuera de dominio).
- Los archivos que se versionan a propósito: `sources.yaml`, `manifest.json`, JSONL etiquetados, CSV de revisión, modelos entrenados pequeños (< 20 MB) y la caché del LLM (< 20 MB). Nada más pesado.
