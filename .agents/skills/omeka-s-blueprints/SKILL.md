---
compatibility: Schema validation script runs with uv or pipx (isolated jsonschema). Deploying needs the optional third-party Omeka-S-Cli.
description: Author, validate, deploy, export, and bundle Omeka S Blueprints, the community JSON format that declares an Omeka S environment (install, modules, themes, vocabularies, resource templates, users, sites, items). Use when writing or reviewing a *.blueprint.json or blueprint.jsonc, using $schema, $import, x-playground or x-omeka-s-cli, or running omeka-s-cli blueprint:validate or blueprint:deploy for a reproducible setup, including resetting an instance and deploying a blueprint again from scratch.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-blueprints
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: 1bcd3f4d15d80914b498efadbd12906c15030dd6
    version: 1.0.1
name: omeka-s-blueprints
---
# Omeka S Blueprints

A Blueprint is a JSON file in a shared, implementation-independent format (<https://github.com/omeka-s-contrib/omeka-s-blueprints>, docs at <https://omeka-s-contrib.github.io/omeka-s-blueprints/>). This is a community specification, not part of Omeka S core. Consumers include Omeka-S-Cli (`blueprint:deploy`), the Omeka S Playground, and the `erseco/alpine-omeka-s` image. Each consumer supports a subset and documents it. The format is pre-1.0 (`v0`): re-check the reference when the schema version changes.

## When to use

Writing, reviewing, validating, deploying, exporting or bundling a Blueprint; making a demo or CI environment reproducible; converting an ad hoc install script into a declarative file.

## 1. Inspect first

1. Find existing blueprints: `*.blueprint.json`, `*.blueprint.jsonc`, `blueprint.json`.
2. Read `$schema`. Use `https://omeka-s-contrib.github.io/omeka-s-blueprints/schema/v0/blueprint-schema.json` (latest `v0.x.y`, non-breaking) or a pinned `.../schema/v0.2.0/...`. Never point at `main`.
3. Which consumer will run it? Check its support matrix: Omeka-S-Cli on an existing instance, Playground in a browser, an image via `OMEKA_BLUEPRINT`. Consumer-specific settings go under `x-playground` or `x-omeka-s-cli`; other consumers ignore `x-*` keys.
4. Is `omeka-s-cli` available (`omeka-s-cli --version`)? It is the preferred validator.

## 2. Format essentials (schema v0.2.0)

Top-level keys (anything else is rejected, except keys starting with `x-`): `$schema`, `meta`, `preferredVersions`, `install`, `modules`, `themes`, `files`, `vocabularies`, `resourceTemplates`, `settings`, `users`, `itemSets`, `items`, `sites`.

- `modules`: a name string or `{name, state: download|install|activate, version, source}`. `source` is a ZIP URL, a git repo (`gh:owner/repo#ref`) or a relative path. Without `source`, the installed module or the omeka.org catalogue is used.
- `themes`: same forms without `state`. `default` ships with Omeka S.
- `files`: `{source, destination, extract}`; `destination` must stay inside the Omeka S root (no absolute paths, no `..`).
- `users`: identified by `email`; `role` (`global_admin`, `site_admin`, `editor`, `reviewer`, `author`, `researcher`, or a module role). Avoid `password` in blueprints that reach production.
- `sites`: `title`, `slug`, `theme` (must be in `themes`, `default` always counts), `isPublic`, `setAsDefault`, `permissions: [{user, role: viewer|editor|admin}]`.
- `itemSets` / `items`: sample content, or (schema v0.2.0 only) `{source: "./x.jsonld"}` portable JSON-LD entries and `onError: fail|skip`. See `omeka-s-linked-data`.
- `$import: "path-or-url"` splices another file's entries into a list. Duplicates (same identity: module name, user email, vocabulary namespace URI, site slug, ...) merge into the first entry.
- Relative paths resolve against the file that declares them and may not escape the blueprint's root; absolute paths and `file:`/`php:` schemes are rejected.
- `.jsonc` (comments, trailing commas) is read by Omeka-S-Cli and the Playground.

Details and edge cases: [references/format-notes.md](references/format-notes.md). Working examples: [assets/examples](assets/examples).

## 3. Author

1. Start from `assets/examples/minimal.blueprint.json`. Add only the keys the task needs.
2. Pin versions for reproducibility (`version` or a release ZIP/`#ref`), not branch heads.
3. Put per-consumer settings in `x-*` blocks; do not invent top-level keys.
4. Keep secrets out: pass admin passwords at deploy time (`--admin-password "$ADMIN_PASSWORD"`), not in the file.
5. Mark sample content `"onError": "skip"` so a broken link does not stop a demo. It needs a schema v0.2.0 consumer (see the version check in section 4).

## 4. Validate (do this before every deploy)

```bash
omeka-s-cli blueprint:validate site.blueprint.jsonc              # schema + $import + cross-references
omeka-s-cli blueprint:validate site.blueprint.jsonc --json       # machine-readable result
omeka-s-cli blueprint:validate partial.json --as modules          # validate an imported partial
omeka-s-cli blueprint:validate bundle/blueprint.json --self-contained
```

**Version check (verified with Omeka-S-Cli 1.0.1, `BlueprintValidator::SCHEMA_SOURCE`):** Omeka-S-Cli 1.0.0 and later validate and deploy against Blueprint schema **v0.2.0**, the version bundled with this skill, including `onError` on `items` and `itemSets`, `assignNewItems` on sites, and `{source}` entries for portable item and item-set JSON-LD files. Releases up to 0.22.0, still bundled in some container images, validate against v0.1.0 and reject those keys (`Additional object properties are not allowed: onError`). Check `omeka-s-cli --version`: on an older CLI, update it or keep to v0.1.0 keys, and say which version you validated against. `blueprint:validate` exits non-zero (255) for an invalid file and prints `Blueprint validation failed`; always read its output, and use `--json` in scripts.

Without the CLI, validate against the vendored schema (JSON Schema 2020-12). From this skill's directory:

```bash
uv run scripts/validate_schema.py my.blueprint.json          # or: pipx run scripts/validate_schema.py my.blueprint.json
```

`uv` (or `pipx`) runs the script in an isolated environment with `jsonschema` pinned in the script header, so nothing is installed into the system Python. Exit codes: 0 valid, 1 schema violations, 2 unreadable input, 3 `jsonschema` unavailable (with plain `python3` and no `jsonschema`). Add `--json` for machine-readable output. If neither tool is available, say so and fall back to the pre-check below, reporting that full validation was not performed.

[scripts/check_blueprint.py](scripts/check_blueprint.py) is a dependency-free pre-check for common mistakes (unknown or legacy top-level keys, bad enums, absolute paths, escaping `destination`). It does not resolve `$import` and misses some schema rules; a clean pre-check is not a pass. Run it with `python3 scripts/check_blueprint.py FILE` (exit 0 clean, 1 problems, 2 unreadable; a `users[].password` is only a warning, since Playground demos need one).

## 5. Deploy, export, bundle (Omeka-S-Cli)

```bash
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --dry-run     # preview on an installed instance
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --force       # apply; existing records are skipped, settings and files rewritten
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --force --update   # also reconcile changed ones
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core,modules,themes --force   # re-apply selected phases
omeka-s-cli blueprint:export snapshot.blueprint.jsonc [--include site-permissions]
omeka-s-cli blueprint:download site.blueprint.jsonc --base-path DIR          # fetch core, modules, themes only
omeka-s-cli blueprint:bundle site.blueprint.jsonc ./bundle                   # self-contained directory
omeka-s-cli blueprint:deploy ./bundle/blueprint.json --self-contained --skip core --force
```

Omeka-S-Cli runs phases in this order: `core`, `modules`, `themes`, `files`, `vocabularies`, `resourceTemplates`, `users`, `sites`, `itemSets`, `items`, `settings` (`--skip` takes a comma-separated list of them). List modules after the modules they depend on (Common first). A config entry that cannot be applied stops the deploy. On an already installed instance the CLI demands `--skip core --force`: treat that as a prompt to confirm the instance is disposable. Repeat deploys skip records that exist (unless `--update`), but write `settings` and `files` every time, overwriting changes made in the admin.

The core phase installs Omeka S: it downloads the release (from `install.source`, else `preferredVersions.omeka`, else the latest) into `--base-path`, writes `config/database.ini` from `--db-host`, `--db-name`, `--db-user`, `--db-password` (a fresh deploy without them fails before the download), and installs with the `--admin-*` options or `install.admin`. It refuses an instance that is already installed, and stops if the database can't be reached. To reset an instance and deploy from scratch, empty the database first (destructive: back up and ask):

```bash
omeka-s-cli db:clear --force    # Omeka-S-Cli 1.0.1+; drops every table, no undo
omeka-s-cli blueprint:deploy site.blueprint.jsonc --base-path /var/www/omeka-s --admin-password "$ADMIN_PASSWORD"
```

A reset keeps `config/database.ini`, `modules/` and `themes/`. `--force` without `--skip core` still resets an installed instance, but that is deprecated: use `db:clear`.

## 6. Decision rules

- Validate first, `--dry-run` second, deploy third. Report each result.
- A deploy changes users, settings and sites: never run it against production without explicit approval and a backup.
- Do not copy Playground-only behaviour (autologin, MEMFS, `x-playground`) into CLI deployments or the reverse; the consumers differ (for example, Omeka-S-Cli sets no default site unless `setAsDefault`).
- When a consumer rejects something the schema allows, consult its support matrix; do not weaken the blueprint to pass.

## 7. Common mistakes

- Legacy keys from the earlier Playground format (`login`, `landingPage`, `debug`, `phpConstants` at top level). They now live under `install.admin` or `x-playground`.
- Unknown top-level keys, or `x-` keys placed inside list entries.
- `destination` with `..` or an absolute path; `source` as an absolute path.
- A site `theme` that is not in `themes`.
- Two `$import`s declaring the same module with conflicting versions (later fields override the first).
- Assuming `main` of the schema repository is stable.

## References

- [references/format-notes.md](references/format-notes.md)
- Schema copy and provenance: [assets/schema](assets/schema)
