# Repository Guidelines

This guide helps contributors work effectively across the backend (FastAPI/Python) and desktop frontend (React/Vite/Tauri). A directory-specific AGENTS.md may override these rules (see `BillNote_frontend/AGENTS.md`).

## Project Structure & Module Organization
- `backend/` — FastAPI service. App code in `backend/app/` (routers, services, utils); entrypoint `backend/main.py`; tests in `backend/tests/`; packaging script `backend/build.sh`; data/artifacts in `backend/static/`, `backend/uploads/`, `backend/note_results/`.
- `BillNote_frontend/` — React + Vite + Tauri app. Source in `src/`, Tauri in `src-tauri/`, build output in `dist/`.
- `doc/`, `docker-compose*.yml`, `nginx/` — docs, deployment, and reverse proxy assets.

## Build, Test, and Development Commands
- Backend setup: `cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.
- Run API: `python backend/main.py` (or `uvicorn backend.main:app --reload --port 8483`).
- Backend tests: `cd backend && python run_tests.py --category all -v -c` (generates coverage to `htmlcov/`).
- Frontend install: `cd BillNote_frontend && pnpm install`.
- Frontend dev: `pnpm dev` (Vite dev server). Lint: `pnpm lint`.
- Package desktop: `cd backend && ./build.sh` then `cd ../BillNote_frontend && pnpm tauri build`.

## Coding Style & Naming Conventions
- Python: PEP 8, 4-space indent; `snake_case` for functions/vars, `PascalCase` for classes, constants `UPPER_SNAKE_CASE`. Keep modules cohesive under `app/routers`, `app/services`, `app/utils`.
- TypeScript/React: ESLint + Prettier enforced (run `pnpm lint`). `camelCase` for vars/functions, `PascalCase` for components and `.tsx` files. Keep components small and typed; co-locate styles/assets under `src/`.

## Testing Guidelines
- Backend: `pytest` in `backend/tests/`; name files `test_*.py` and functions `test_*`. Target ≥80% coverage for changed code (`--coverage`). Include integration tests when touching routers/services.
- Frontend: no default unit test runner. If adding tests, use Vitest/Jest with files under `src/**/__tests__/`.

## Commit & Pull Request Guidelines
- Use Conventional Commits where possible: `feat:`, `fix:`, `refactor:`, `docs:`, `build:`, `chore:`.
- PRs include: clear description, linked issues, test plan/output, and UI screenshots/GIFs when applicable. Keep changes focused; update docs and `backend/.env.example` when config changes.

## Security & Configuration Tips
- Copy `backend/.env.example` → `backend/.env` and set `BACKEND_HOST`, `BACKEND_PORT`, provider keys, and paths (`STATIC`, `OUT_DIR`). Never commit secrets. Prefer `docker-compose*.yml` for GPU-enabled runs.

