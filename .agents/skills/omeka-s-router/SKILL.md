---
description: Classify an Omeka S project (core installation, module, theme, Blueprint, CLI extension, Docker setup) and its target version when the repository type is unclear or a task spans several areas, for example a module that ships a theme, a Blueprint and a compose file. Use when asked to inspect, triage or get oriented in an unfamiliar Omeka S codebase, or when it is unclear which Omeka S skill applies. Not for Omeka Classic, or for tasks that already fit one specific Omeka S skill.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-router
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: 71588c2bf166c266adef31d21d55a7fb37623e02
    version: 1.0.1
name: omeka-s-router
---
# Omeka S router

Classify the working directory, check versions, and choose the right workflow before changing anything.

## When to use

- The repository type is unclear, or you are new to an Omeka S codebase and need to know what it is and which version it targets.
- A task spans several areas (for example a module that also ships a theme, a Blueprint and a compose file) and you must decide the order of work.
- A request says "Omeka" but not what it concerns, or it may be about Omeka Classic rather than Omeka S.

Do **not** use this skill when the task already clearly fits one Omeka S skill (for example "add an event listener to this module"): go straight to that skill and check the version there.

## Omeka S or Omeka Classic?

Omeka S (multi-site, Laminas, `Module.php`, `config/module.ini`, `/api` with `key_identity`/`key_credential`) and Omeka Classic (single-site, `plugin.ini`, a `*Plugin.php` class and hooks) are different products. These skills cover **Omeka S only**. If the markers point to Classic (`plugin.ini` with a `*Plugin.php` class, `application/models/Item.php`), say so and do not apply Omeka S guidance.

## 1. Inspect

Run the read-only detector (Python 3.8+, standard library only):

```bash
python3 scripts/detect_omeka_project.py .          # path is relative to this skill; use the skill's real location
```

It prints JSON: `kinds`, per-kind `findings` (name, version, `omeka_version_constraint`, tests found), `tooling` and `suggested_skills`. A directory can be several kinds at once (a module repo with a `blueprint.json` and a `Dockerfile`).

If the script is unavailable, look for these markers yourself:

| Kind | Markers |
|---|---|
| Core installation | `bootstrap.php`, `application/config/application.config.php`, `modules/`, `themes/`, `files/`; version in `application/Module.php` (`const VERSION`) |
| Module | `config/module.ini` (`[info]` with `name`, `version`) and `Module.php` |
| Theme | `config/theme.ini` (`[info]` with `name`); usually `view/layout/layout.phtml` |
| Blueprint | `*.blueprint.json[c]`, `blueprint.json`, or a `$schema` pointing at `omeka-s-blueprints` |
| CLI extension | `omeka_s_cli` key in `config/module.config.php`, or `omeka-s-contrib/omeka-s-cli-extension` in `composer.json` (Omeka-S-Cli itself requires that package, so the detector also flags the CLI's own repository) |
| Docker | `Dockerfile` / `compose.yaml` that mention Omeka |
| Omeka Classic (not covered) | `plugin.ini` with a `*Plugin.php` class, or `application/models/Item.php` with `application/libraries/Omeka` |

## 2. Determine versions

Never assume a version. Establish, in order:

1. Target Omeka S version: `application/Module.php`, `omeka-s-cli core:version`, or the module's `omeka_version_constraint` in `config/module.ini` / `config/theme.ini`.
2. PHP version: `php -v`, `composer.json` `require.php`, `config.platform.php`. Omeka S 4.0 and 4.1 require PHP 7.4 or newer, 4.2 requires 8.1, 4.3 requires 8.2 (core `composer.json`).
3. Tooling present: Composer, npm, Make, PHPUnit config, GitHub Actions.

If the target version cannot be found, say so and state the version you are assuming. Do not apply 4.x-only features to a 3.x project (or the reverse) without checking.

## 3. Route

| Task | Go to workflow |
|---|---|
| Create or change a module (`Module.php`, services, events, entities, forms) | `omeka-s-module-development` |
| Create or change theme templates, assets, blocks | `omeka-s-theme-development` |
| Call or script the REST API | `omeka-s-rest-api` |
| Tests, fixtures, CI, browser checks | `omeka-s-testing` |
| Measure how good existing tests are, find weak assertions (mutation testing, Infection, StrykerJS) | `omeka-s-mutation-testing` |
| Auth, ACL, uploads, XSS/CSRF/SQLi review | `omeka-s-security` |
| Install, update or administer an instance from the shell | `omeka-s-cli` |
| Write or validate a Blueprint | `omeka-s-blueprints` |
| Try something in the browser, share a reproducible demo | `omeka-s-playground` |
| Vocabularies, resource templates, JSON-LD, portable references | `omeka-s-linked-data` |
| Add commands to the CLI from a module | `omeka-s-cli-extension` |
| Containers and compose files | `omeka-s-docker` |

These are separate skills. If one is not installed, continue with the general guidance below and tell the user which skill would help.

## Ground rules that apply everywhere

- Extend Omeka S through modules, themes and configuration; do not patch `application/` core.
- Distinguish official Omeka S behaviour (core source and omeka.org docs) from community conventions (Blueprints, `o-ref`, Omeka-S-Cli) and from project-specific conventions (a particular Docker image or module template). Say which one you are relying on.
- Verify claims against the target version's source (`application/src/...`) when documentation is ambiguous.
- Do not run destructive commands (`core:update`, `db:import`, `db:clear`, `module:delete --force`, `blueprint:deploy --force`, database drops) on an instance you have not been told is disposable. Prefer `--dry-run` first.
- Never print or commit credentials, API keys (`key_identity` / `key_credential`) or `config/database.ini`.

## Verification

- Re-run the detector after restructuring a project.
- State the detected kind, versions and chosen workflow back to the user before editing.

## If detection fails

`kinds: ["unknown"]` means no Omeka markers were found. Check whether you are inside a subdirectory (`modules/<Name>/` or `themes/<name>/` inside an installation), or ask: "Is this an Omeka S module, a theme, an installation, or something else?"
