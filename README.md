# Omeka S Module Template

[![codecov](https://codecov.io/gh/ateeducacion/omeka-s-ModuleTemplate/branch/main/graph/badge.svg)](https://codecov.io/gh/ateeducacion/omeka-s-ModuleTemplate)


<a href="https://ateeducacion.github.io/omeka-s-playground/?blueprint=https%3A%2F%2Fraw.githubusercontent.com%2Fateeducacion%2Fomeka-s-ModuleTemplate%2Frefs%2Fheads%2Fmain%2Fblueprint.json">
  <img src="https://raw.githubusercontent.com/ateeducacion/omeka-s-ModuleTemplate/refs/heads/main/.github/assets/playground-preview-button.svg" alt="Try ModuleTemplate in your browser" width="224">
</a><br>
<small><a href="https://ateeducacion.github.io/omeka-s-playground/?blueprint=https%3A%2F%2Fraw.githubusercontent.com%2Fateeducacion%2Fomeka-s-ModuleTemplate%2Frefs%2Fheads%2Fmain%2Fblueprint.json">Try in your browser</a></small>

![Screenshot of the module](https://raw.githubusercontent.com/ateeducacion/omeka-s-ModuleTemplate/refs/heads/main/.github/assets/screenshot.png)

This repository provides a minimal, modern template for building custom modules for Omeka S. It includes a Docker-based dev environment, packaging helpers, i18n utilities, and a clean starting structure.

## Quick Start (Docker)

- Requirements: Docker Desktop 4+, Make
- Start stack: `make up` then open `http://localhost:8080`
- Stop stack: `make down`

This template uses the image `erseco/alpine-omeka-s:4.2` (the newest Omeka S 4.2 release, as the Playground), which boots Omeka S with sensible defaults and tooling.
It stores the data in a SQLite file in the `omekas_data` volume, so there is no database service. SQLite support is experimental and for development only.
`blueprint.json` is the same file as the Omeka S Playground: on the first start it installs Omeka S from its `install` block (title, locale, timezone, administrator), and on every start it applies the rest (users, this module, the demo site).
To start again from scratch, run `make clean`.

### Sample Data

- A ready-to-use CSV lives at `data/sample_data.csv`.
- On first boot, the container will automatically import it if present.
- Import manually any time: `make import-sample`

Users created automatically (from `blueprint.json`; the administrator comes from `install.admin`):
- `admin@example.com` (global_admin) password: `password`
- `editor@example.com` (editor) password: `1234`

### Useful Make Targets

- `make up` / `make upd`: Run in foreground/background
- `make down` / `make clean`: Stop, optionally remove volumes
- `make logs`: Tail container logs
- `make shell`: Shell into the `omekas` container
- `make import-sample`: Import the CSV at `$OMEKA_CSV_IMPORT_FILE`
- `make enable-module`: Enable this module inside Omeka S
- `make test`: Run PHPUnit tests
- `make package VERSION=x.y.z`: Build a distributable ZIP

Run `make help` to see all targets.

## Project Structure

```text
ModuleTemplate/
├── config/
│   └── module.ini               # Module metadata
├── src/
│   └── Module.php               # Main module class (entry point)
├── view/                        # Templates (optional)
├── asset/                       # Static assets (JS, CSS, images)
├── language/                    # Translations (.po/.mo)
├── test/                        # Unit tests and bootstrap
├── data/sample_3d_data.csv      # Optional sample dataset for CSVImport
├── docker-compose.yml           # Dev stack using alpine-omeka-s:4.2 on SQLite
├── Makefile                     # Dev helpers (docker, i18n, tests, packaging)
└── README.md                    # This file
```

## Customizing the Template

- Rename namespaces in `composer.json` and under `src/` to your module’s name.
- Update `config/module.ini` with your module’s metadata.
- Adjust `docker-compose.yml` to mount your module directory name in `/var/www/html/volume/modules/<YourModule>`.

## Requirements

- Omeka S 4.x or later
- PHP 8.3 or later (8.3 is the minimum source-compatibility target; 8.4 is the recommended runtime)

> Omeka S checks `omeka_version_constraint` when it discovers a module, but it does
> not check the module's PHP requirement when installing from a ZIP. Upgrade PHP
> before installing or activating this module.

## License

Published under the GNU GPLv3 license. See [LICENSE](LICENSE).

## Coverage

Run `make test-coverage` with PCOV or Xdebug enabled. CI measures `Module.php` and all PHP files in `src/`, requires at least 90% line coverage, and uploads the Clover report to Codecov using GitHub OIDC. Codecov requires 90% for both project and patch coverage.
