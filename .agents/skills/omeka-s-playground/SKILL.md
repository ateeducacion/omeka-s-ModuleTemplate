---
compatibility: Optional link-builder script needs Python 3.8+; the Playground itself needs a modern browser and network access.
description: Run Omeka S in the browser with the third-party Omeka S Playground (WebAssembly PHP) for demos, bug reproduction, and module, theme or pull request previews. Use when a no-install Omeka S, a shareable demo link, a Playground blueprint-url or blueprint link, x-playground settings, or a disposable environment to try a module, theme or Blueprint is needed.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-playground
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: a9b6958946378f385bacd351af91b9bccb55e063
    version: 1.0.1
name: omeka-s-playground
---
# Omeka S Playground

The Playground (<https://github.com/ateeducacion/omeka-s-playground>, live at <https://ateeducacion.github.io/omeka-s-playground/>) runs Omeka S in the browser using WebAssembly PHP (`@php-wasm/web`) and an in-memory SQLite database. It is a community project, not an official Omeka product. It is experimental: always confirm behaviour in the current docs (<https://github.com/ateeducacion/omeka-s-playground/tree/main/docs>).

## When to use

- Show or share a module, theme or Blueprint without installing anything.
- Reproduce a bug from a clean, known state; attach a link to an issue.
- Preview a pull request.

Not for: production data, long-running work, performance or load testing, or anything that must persist (state lives in memory and disappears when the tab closes; this is by design). The runtime is not equivalent to a MySQL/MariaDB production stack: Omeka S itself supports only MySQL/MariaDB, so confirm database-specific behaviour on a real stack.

## 1. Inspect first

- What should boot: core only, plus a module/theme ZIP, plus sample content? Gather ZIP URLs (release assets or GitHub archive) and module/theme names.
- Is there an existing Blueprint (`omeka-s-blueprints`)? The Playground reads the shared format; browser-only settings go under `x-playground`.
- Needed Omeka S and PHP versions: set `preferredVersions` (`omeka`, `php`) in the Blueprint; the settings panel offers PHP 8.1 to 8.5 (default 8.3 at the time of writing).

## 2. Open it

| Goal | How |
|---|---|
| Default instance | Open the live URL. Default login `admin@example.com` / `password` (configurable) |
| Blueprint by URL | `?blueprint-url=<https URL>`; the host must allow CORS (GitHub raw URLs do); relative paths resolve against that URL |
| Inline Blueprint | `?blueprint=<base64url JSON>` (gzip-compressed base64url is accepted too; the older `?blueprint-data=` still works but is deprecated); no root, so use absolute URLs for sources |
| Import a file | The **Import** button in the side panel |

Generate an inline link from a Blueprint file:

```bash
python3 scripts/make_playground_url.py my.blueprint.json
```

The script embeds the JSON in the link (nothing is uploaded) and warns when the URL gets long. Do not put secrets in such links.

## 3. Write the Blueprint for the Playground

Start from the shared format (see `omeka-s-blueprints`), then add:

```json
"x-playground": { "landingPage": "/admin", "login": { "email": "editor@example.org", "password": "demo-only" } }
```

- `landingPage` should start with `/` (it is normalised); `/admin` is the safest default.
- `login` must name a user the Blueprint creates, or autologin fails. Defaults to `install.admin`, then the first user. Give `password` too: without it the Playground uses the first user's password, not the named user's.
- `debug.enabled` turns on diagnostics while troubleshooting; `phpConstants` defines PHP constants before boot.
- Modules and themes: ZIP URLs, GitHub repositories, or the omeka.org catalogue; other git hosts are rejected. Remote GitHub archive ZIPs need an explicit `name`.
- Content (`itemSets`, `items`) is seeded once per scope, so reloads do not duplicate it.
- Key differences from Omeka-S-Cli (for example existing users updated on every boot; `assignNewItems` was ignored until the Playground's `main` of December 2026 and now applies when a site is created) are listed in the Playground's support matrix: read it before assuming parity.

## 4. Pull request previews

The community action `ateeducacion/action-omeka-s-playground-pr-preview` posts a sticky PR comment with a Playground link built from a ZIP URL:

```yaml
# the job needs: permissions: { contents: read, pull-requests: write }
- uses: ateeducacion/action-omeka-s-playground-pr-preview@v1
  with:
    github-token: ${{ secrets.GITHUB_TOKEN }}
    zip-url: https://github.com/${{ github.repository }}/archive/refs/heads/${{ github.head_ref }}.zip
    addon-name: MyModule
    addon-type: module
```

Check the action's README for current inputs. Workflows that run on `pull_request` from forks have read-only tokens; do not switch to `pull_request_target` to make comments work without a security review.

## 5. Troubleshooting

- Boots on the wrong page: check `x-playground.landingPage` and whether autologin redirected.
- Module/theme does not install: check ZIP URL reachability (CORS), correct top-level folder name, `addon-name`, and compatibility with the selected Omeka S/PHP version.
- Media fails to load: remote media needs a reachable URL that allows browser fetches.
- Blueprint import "does nothing": check the console for schema errors; validate first (`omeka-s-blueprints`).
- PHP runtime crash (WASM memory): reduce modules/content, or reload; the Playground snapshots and restores state automatically when it can.

## 6. Verify

Open the link in a fresh tab; confirm the admin loads, the module/theme appears as installed, sample content exists, and the landing page is correct. Say what you actually opened: you cannot confirm a browser result by reading the Blueprint alone.

## References

- [references/support-notes.md](references/support-notes.md)
