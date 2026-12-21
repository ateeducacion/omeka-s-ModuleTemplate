# Blueprint format notes

Source: omeka-s-contrib/omeka-s-blueprints at commit 9a49c1d (schema v0.2.0), `docs/reference.md`, plus the Omeka-S-Cli v1.0.1 and Omeka S Playground docs for consumer behaviour. These are community specifications.

## Identity and merging

| List | Identity (case-insensitive) |
|---|---|
| `modules`, `themes` | `name` |
| `users` | `email` |
| `vocabularies` | `namespaceUri` |
| `resourceTemplates` | `label` (when given) |
| `sites` | `slug` (when given) |
| `itemSets`, `items` | `title` (when given) |
| `files` | none: every entry applies in order |

After `$import` expansion, entries with the same identity merge into the first (later fields replace earlier ones, position stays). Consumers should warn when the later entry changes something.

## Sources

A `source`, `$import` or media `url` is a relative path, an `http(s)://` URL, or a git source (`gh:owner/repo[#ref]`, `gl:`, `git@host:path.git[#ref]`). `gh:owner/repo[@ref]:path` addresses a file in a repository. No fallback: a missing or unreachable source is an error (never another release or an installed copy). Relative paths must stay within the root (the blueprint's folder; wider only if a consumer allows, e.g. Omeka-S-Cli `--root`).

## Consumer differences worth remembering

- Omeka-S-Cli validates against schema v0.2.0 (`BlueprintValidator::SCHEMA_SOURCE`). It installs the core from `install.source` when given, else `preferredVersions.omeka`, else the latest release; with `onError: skip` a failing item or item set is left out with a warning and listed at the end (exit 0). For media other than a `url` it has its own entries under `x-omeka-s-cli.itemSets` / `x-omeka-s-cli.items`.
- Omeka-S-Cli applies a module given only by name with state `activate`; `install` installs without enabling; `download` only places files. It needs the Common module for resource templates. It changes existing records only with `--update`.
- Playground ignores `install.source`, runs in a browser (WebAssembly PHP), provisions content once per scope, and reads `x-playground` (`landingPage`, `login`, `debug`, `phpConstants`).
- `alpine-omeka-s` runs `blueprint:deploy` from `OMEKA_BLUEPRINT`; `OMEKA_BLUEPRINT_ON_ERROR` (`abort`|`warn`) and `OMEKA_BLUEPRINT_SKIP` tune it (project-specific, not part of the format).

## Fixtures worth reusing

The upstream repository ships `fixtures/valid`, `fixtures/invalid` and `fixtures/resolution` for testing resolvers. When reporting a compatibility problem upstream, add the blueprint as a fixture in a pull request.
