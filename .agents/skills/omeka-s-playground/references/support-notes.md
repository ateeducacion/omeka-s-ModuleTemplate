# Playground support notes

Source: `ateeducacion/omeka-s-playground` docs (`docs/blueprint-json.md`, `README.md`, `docs/getting-started.md`) at commit 540a75e. Re-check on update.

- Runtime: `@php-wasm/web` in a Service Worker architecture; Omeka core extracted to an in-memory filesystem; SQLite in memory; no persistence. Stock Omeka S has no SQLite support: each Omeka version is built from its own SQLite branch of `ateeducacion/omeka-s` (`feature/experimental-sqlite-support-4.3`, `-4.2`, `-4.1`; develop from `feature/experimental-sqlite-support`), per the Playground README.
- Provisioning order after install (Playground `docs/blueprint-json.md`, same as Omeka-S-Cli): modules and themes; `files`; vocabularies, then resource templates; users, then sites and their permissions; `settings` last; then item sets and items. Steps up to `settings` run on every boot; content is seeded once per scope.
- Schema validation: strict when `$schema` is the shared `v0` schema; other blueprints (legacy format) only warn.
- Legacy Playground-format keys (`login`, `landingPage`, `debug`, `phpConstants` at the top level) still load but should move to `install.admin` / `x-playground`.
- Make targets for local development: `make up`, `make test`, `make lint` (Node 24+, Composer).
