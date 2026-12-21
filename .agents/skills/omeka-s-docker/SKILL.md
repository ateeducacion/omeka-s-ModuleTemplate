---
compatibility: Needs Docker with the Compose plugin; images are pulled over the network.
description: Run, build, and troubleshoot Omeka S in containers with Docker and Docker Compose, including Dockerfiles and compose.yaml for Omeka S, MySQL or MariaDB services, mounting modules and themes, persisting files and database volumes, and the community erseco/alpine-omeka-s image and its environment variables. Use when containerising or debugging an Omeka S development or deployment environment.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-docker
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: afd8ae5e233027155439ac01d8f26ae35ee470c2
    version: 1.0.1
name: omeka-s-docker
---
# Omeka S in containers

Omeka S has no single official container image. This skill covers container-independent requirements and, as one concrete community option, the `erseco/alpine-omeka-s` image (<https://github.com/erseco/alpine-omeka-s>). Its environment variables and conventions are specific to that image, not Omeka S standards.

## When to use

Local development stacks, CI environments, demos, or deployments that must be reproducible.

## 1. Inspect first

- Existing `Dockerfile`, `compose.yaml`/`docker-compose.yml`, `.env`, and which image/tag they use.
- Target Omeka S version and PHP version (core 4.2 needs PHP >= 8.1, CI matrix 8.1 to 8.5; core 4.3 needs PHP >= 8.2, CI matrix 8.2 to 8.6).
- Is data persistent? Identify the database volume and the Omeka `files/` volume before changing anything.
- Is Docker available (`docker --version`, `docker compose version`)? Do not start containers the user did not ask for.

## 2. Container-independent requirements

- Web server + PHP with the extensions core `composer.json` requires (4.2.1 and 4.3.0: `fileinfo`, `mbstring`, `pdo_mysql`, `xml`), plus an image library (GD or ImageMagick) for thumbnails and `zip` for module/theme installs by `omeka-s-cli`. Re-check `composer.json` and the installer's environment check (`CheckEnvironmentTask`) for your version.
- MySQL or MariaDB: the supported databases. SQLite is not supported by stock Omeka S.
- Writable, persistent `files/` (uploads and derivatives); `config/database.ini` supplied by secret/env at start, never baked into an image.
- Run the web process as a non-root user; keep module/theme directories owned consistently so `omeka-s-cli` and the web server can both write.
- Pin image tags (a version or digest), not `latest`, in anything reproducible.

## 3. Using `erseco/alpine-omeka-s`

Minimal compose (from the image README):

```yaml
services:
  mariadb:
    image: mariadb:lts
    environment: {MYSQL_ROOT_PASSWORD: "${MYSQL_ROOT_PASSWORD:?set it}", MYSQL_DATABASE: omeka_s, MYSQL_USER: omeka_s, MYSQL_PASSWORD: "${DB_PASSWORD:?set it}"}
    volumes: [mariadb_data:/var/lib/mysql]
  omeka-s:
    image: erseco/alpine-omeka-s:4.3
    ports: ["8080:8080"]
    environment:
      OMEKA_ADMIN_EMAIL: admin@example.org
      OMEKA_ADMIN_PASSWORD: ${OMEKA_ADMIN_PASSWORD:?set it}
      OMEKA_SITE_TITLE: "My Omeka S Site"
      DB_HOST: mariadb
      DB_NAME: omeka_s
      DB_USER: omeka_s
      DB_PASSWORD: ${DB_PASSWORD:?set it}
    volumes: [omeka_data:/var/www/html/volume]
    depends_on: [mariadb]
volumes: {mariadb_data: {}, omeka_data: {}}
```

Image-specific facts (README on `main` after the v4.3.0 release): installation runs only when `OMEKA_ADMIN_EMAIL`, `OMEKA_ADMIN_PASSWORD` and `OMEKA_SITE_TITLE` are all set; other variables: `OMEKA_ADMIN_NAME`, `OMEKA_TIMEZONE`, `OMEKA_LOCALE`, `OMEKA_THEMES`, `OMEKA_MODULES` (space-separated names), `OMEKA_CSV_IMPORT_FILE`, `OMEKA_BLUEPRINT` (+ `OMEKA_BLUEPRINT_ON_ERROR`: `abort`|`warn`, `OMEKA_BLUEPRINT_SKIP`), `DB_HOST/PORT/NAME/USER/PASSWORD`, `DB_DRIVER` + `DB_SQLITE_PATH` (experimental SQLite), `PRE_CONFIGURE_COMMANDS`, `POST_CONFIGURE_COMMANDS`. Tags: `latest` and `4.3` follow the newest 4.3.x, `4.2` the newest 4.2.x, `4.1` stays on 4.1.1 (PHP 8.3); `vX.Y.Z` pins one release; `develop` tracks the development branch. The image bundles a pinned `omeka-s-cli` (1.0.1 in the v4.3.0 image, checked by sha256 at build); blueprint support and the `db:*` commands depend on that CLI version: check `docker compose exec omeka-s omeka-s-cli --version`, since a rebuilt tag may carry a newer CLI.

- Development: `APPLICATION_ENV=development` (or `OPCACHE_ENABLE=0`) makes OPcache validate timestamps so mounted module code changes show immediately.
- Experimental SQLite mode (`DB_DRIVER=pdo_sqlite`) is for development, demos and CI only. Stock Omeka S has no SQLite support: the image patches core at build time from a fork (4.1.x to 4.3.x and `develop`). Modules with MySQL-specific SQL may fail, and `omeka-s-cli` `db:export`, `db:import` and `db:clear` refuse a SQLite database.
- Mount a module or theme under development read-write into `/var/www/html/modules/<Name>` (or `themes/`), then install it: `docker compose exec omeka-s omeka-s-cli module:install <Name>`.

## 4. Decision rules

- Secrets via environment from the shell, an `.env` file that is git-ignored, or Docker secrets; never in the compose file in version control.
- Do not run `docker compose down -v` (deletes volumes) or recreate the database container on an instance with data unless the user confirms.
- Back up the database and `files/` before upgrading the image tag; run `omeka-s-cli core:migrate` / the admin "Update database" step as needed after a core upgrade. From Omeka-S-Cli 1.0.0 the commands that start Omeka S (module, theme, user, site, item, settings...) refuse to run while migrations are pending (`core:*` and `db:*` still work), so a provisioning script that skips `core:migrate` fails loudly. Before moving a stack to the 4.3 tag, check that every installed module supports Omeka S 4.3 (`omeka_version_constraint` in its `module.ini`).
- Verify image provenance and licence before using third-party images in production.
- For custom images: multi-stage build, pin the Omeka S release and verify its checksum, no credentials in layers, `.dockerignore` for `.git` and local config.

## 5. Database backups in containers

Omeka-S-Cli's `db:export`/`db:import` need the MariaDB or MySQL client tools in the Omeka S container. `erseco/alpine-omeka-s` does not install them (Dockerfile at commits 85d3ce0 and 907f34e, the v4.3.0 image; verified: `db:export` fails with `Neither mariadb-dump and mariadb nor mysqldump and mysql were found`). Add `mariadb-client` in a derived image (`USER root`, `RUN apk add --no-cache mariadb-client`, then back to the image's user), or dump from the database container with its own tools.

Stream the dump to the host, since `db:export` refuses (without `--force`) a path inside the Omeka S folder (`/var/www/html`, which includes the image's `volume/`):

```bash
umask 077   # the host file gets your umask, not the 600 the CLI uses for files it writes
docker compose exec -T omeka-s omeka-s-cli db:export --gzip - > omeka-"$(date +%F)".sql.gz
docker compose exec -T omeka-s omeka-s-cli db:import - --force < omeka-2026-12-09.sql.gz   # replaces the whole database
```

`db:import` is destructive: ask first. Back up the `files/` data volume as well.

## 6. Common mistakes

- Starting Omeka before the database accepts connections (use healthchecks or retries).
- Losing uploads because `files/` is not a volume.
- Mounting a module with wrong ownership so the web user cannot write.
- `latest` tags changing under a reproducible build.
- Editing code with OPcache timestamp validation disabled and wondering why nothing changes.

## 7. Verify

```bash
docker compose config -q                                  # compose file parses
docker compose up -d && docker compose ps
docker compose exec omeka-s omeka-s-cli core:status       # when the CLI is present
curl -fsS -o /dev/null -w '%{http_code}\n' http://localhost:8080/
```

Report which of these you ran, and clean up containers you started (`docker compose down` without `-v`, unless told otherwise).

## References

- [references/image-notes.md](references/image-notes.md)
