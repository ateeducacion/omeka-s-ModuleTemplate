# Skill selection

Reviewed on 2026-09-12. The community `omeka-s` skill in
[szweibel/claude-skills](https://github.com/szweibel/claude-skills/tree/main/omeka-s)
was not installed: it assumes named Docker containers, recommends direct edits to compiled CSS
in one workflow, and includes broad SQL updates to resource visibility and site membership.
Those are unsuitable defaults for this repository. No official Omeka-maintained Agent Skills
collection was identified in this review. Use the [Omeka S developer documentation](https://omeka.org/s/docs/developer/)
and the supported core version for API contracts; local skills describe this project's behavior.

`github-actions-hardening` was installed with `gh skills` from `github/awesome-copilot`.
It applies to the existing CI and the new skill updater. Keep the upstream copy unchanged;
the repository's version-tag policy overrides its SHA-pinning recommendation.
License: `../licenses/github-awesome-copilot-MIT.txt`.

The guidance separates always-needed repository constraints from task-triggered procedures,
following [OpenAI's skills and prompts guidance](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra),
[Anthropic's prompting guidance](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5),
[context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents),
and [Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills).

## Omeka S community skills

Reviewed on 2026-12-10. Eight skills from
[omeka-s-contrib/omeka-s-skills](https://github.com/omeka-s-contrib/omeka-s-skills) (tag
`v0.2.1`, MIT) were installed with
`gh skills install omeka-s-contrib/omeka-s-skills <skill>@v0.2.1 --dir .agents/skills`, so they keep
GitHub provenance and the weekly updater can refresh them. Unlike the `szweibel` skill above, they
forbid core patches, ask for `--dry-run` and confirmation before destructive commands, and keep
credentials out of files. Each skill keeps its upstream `LICENSE.txt`.

| Skill | Why it applies here |
| --- | --- |
| `omeka-s-module-development` | The repository is a module (`Module.php`, `config/module.ini`). |
| `omeka-s-testing` | Stubbed PHPUnit tests under `test/Support`, `make test`, CI. |
| `omeka-s-mutation-testing` | Checks that the PHPUnit tests catch real faults. Nothing is installed: Infection is not a dev dependency and adopting it is a separate, approved change. |
| `omeka-s-security` | Settings form, admin configuration handling and escaped view output. |
| `omeka-s-blueprints` | `blueprint.json` drives the Playground preview. |
| `omeka-s-playground` | `.github/workflows/pr-playground-preview.yml`. |
| `omeka-s-docker` | `docker-compose.yml` uses `erseco/alpine-omeka-s`. |
| `omeka-s-router` | Orientation when a task spans module, Blueprint and compose files. |

Not installed: `omeka-s-theme-development`, `omeka-s-rest-api`, `omeka-s-linked-data`,
`omeka-s-cli` and `omeka-s-cli-extension`, because this module ships no theme, API client,
vocabularies or CLI commands. Install them the same way if that changes.

Project rules take precedence. The module now targets Omeka S `^4.0.0` and PHP `^8.2`, matching the
upstream skills' Omeka S 4.x assumptions.
