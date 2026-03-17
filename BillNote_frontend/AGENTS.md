# Repository Guidelines

## Project Structure & Module Organization
- `src/` — React + TypeScript app: `components/`, `pages/`, `layouts/`, `services/` (Axios API), `hooks/`, `store/` (Zustand), `types/`, `utils/`, `assets/`.
- `public/` — static assets served by Vite.
- `src-tauri/` — Tauri (Rust) desktop wrapper (`tauri.conf.json`, `Cargo.toml`).
- `deploy/` — Nginx config for static hosting. `dist/` — build output.
- Config: `vite.config.ts` sets alias `@` → `src/`, dev proxy for `/api` and `/static`, and reads env from the parent directory. Example env: `.env.tauri` with `VITE_API_BASE_URL`, `VITE_PLATFORM`.

## Build, Test, and Development Commands
- `pnpm dev` — start Vite dev server (defaults to port `3015`).
- `pnpm build` — production build to `dist/`.
- `pnpm preview` — serve the production build locally.
- `pnpm lint` — run ESLint over the codebase.
- Desktop: `pnpm tauri dev` / `pnpm tauri build` (requires Rust toolchain) to run/package the Tauri app.
- Docker (from monorepo root): `docker build -f BillNote_frontend/Dockerfile -t billnote-frontend .` (uses `deploy/default.conf`).

## Coding Style & Naming Conventions
- TypeScript strict mode enabled; path alias `@/*`.
- Prettier: 2 spaces, single quotes, no semicolons, width 100. Run `pnpm prettier --write .` if added locally.
- ESLint: TS + React Hooks rules; avoid non-hook exports in components.
- Names: components `PascalCase`, hooks `useX`, files `kebab-case` or folder `ComponentName/index.tsx`.
- Tailwind: keep utility classes simple; plugin sorts classes automatically.

## Testing Guidelines
- No test runner configured yet. Recommended: Vitest + React Testing Library.
- Place tests under `src/**/__tests__` or alongside files as `*.test.ts(x)`.
- Prefer unit tests for `hooks/` and `utils/`, and smoke tests for pages/components.

## Commit & Pull Request Guidelines
- Use Conventional Commits: `feat:`, `fix:`, `chore:`, `docs:`, `refactor:` (e.g., `fix: handle Bilibili short links`).
- PRs: clear description, linked issues, screenshots for UI, test/verification steps, and note breaking changes.
- Keep diffs focused; run `pnpm lint` and build locally before submitting.

## Security & Configuration Tips
- Do not commit secrets. Place Vite env in repo root as needed (env is read from parent via `loadEnv`).
- Use `services/` for all network calls; avoid hardcoded URLs.
