# Playground support notes

Source: `ateeducacion/omeka-s-playground` docs (`docs/blueprint-json.md`, `README.md`, `docs/getting-started.md`) at commit 540a75e. Re-check on update.

- Runtime: `@php-wasm/web` in a Service Worker architecture; Omeka core extracted to an in-memory filesystem; SQLite in memory; no persistence.
- Boot order: install metadata and admin; users; modules/themes; vocabularies and templates; settings; sites; then content (once per scope).
- Schema validation: strict when `$schema` is the shared `v0` schema; other blueprints (legacy format) only warn.
- Legacy Playground-format keys (`login`, `landingPage`, `debug`, `phpConstants` at the top level) still load but should move to `install.admin` / `x-playground`.
- Make targets for local development: `make up`, `make test`, `make lint` (Node 24+, Composer).
