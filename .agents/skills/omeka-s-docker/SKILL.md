---
compatibility: Needs Docker with the Compose plugin; images are pulled over the network.
description: Run, build, and troubleshoot Omeka S in containers with Docker and Docker Compose, including Dockerfiles and compose.yaml for Omeka S, MySQL or MariaDB services, mounting modules and themes, persisting files and database volumes, and the community erseco/alpine-omeka-s image and its environment variables. Use when containerising or debugging an Omeka S development or deployment environment.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-docker
    github-ref: refs/tags/v0.2.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: 7fd303733daaed41727df5bd6e4c2168cb722ddd
    version: 0.2.1
name: omeka-s-docker
---
# Omeka S in containers

Omeka S has no single official container image. This skill covers container-independent requirements and, as one concrete community option, the `erseco/alpine-omeka-s` image (<https://github.com/erseco/alpine-omeka-s>). Its environment variables and conventions are specific to that image, not Omeka S standards.

## When to use

Local development stacks, CI environments, demos, or deployments that must be reproducible.

## 1. Inspect first

- Existing `Dockerfile`, `compose.yaml`/`docker-compose.yml`, `.env`, and which image/tag they use.
- Target Omeka S version and PHP version (core 4.2 needs PHP >= 8.1; the core CI matrix is 8.1 to 8.5).
- Is data persistent? Identify the database volume and the Omeka `files/` volume before changing anything.
- Is Docker available (`docker --version`, `docker compose version`)? Do not start containers the user did not ask for.

## 2. Container-independent requirements

- Web server + PHP with the extensions core `composer.json` requires (4.2.1: `fileinfo`, `mbstring`, `pdo_mysql`, `xml`), plus an image library (GD or ImageMagick) for thumbnails and `zip` for module/theme installs by `omeka-s-cli`. Re-check `composer.json` and the installer's environment check (`CheckEnvironmentTask`) for your version.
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
    environment: {MYSQL_ROOT_PASSWORD: change-me, MYSQL_DATABASE: omeka_s, MYSQL_USER: omeka_s, MYSQL_PASSWORD: change-me-too}
    volumes: [mariadb_data:/var/lib/mysql]
  omeka-s:
    image: erseco/alpine-omeka-s:4.2
    ports: ["8080:8080"]
    environment:
      OMEKA_ADMIN_EMAIL: admin@example.org
      OMEKA_ADMIN_PASSWORD: ${OMEKA_ADMIN_PASSWORD:?set it}
      OMEKA_SITE_TITLE: "My Omeka S Site"
      DB_HOST: mariadb
      DB_NAME: omeka_s
      DB_USER: omeka_s
      DB_PASSWORD: change-me-too
    volumes: [omeka_data:/var/www/html/volume]
    depends_on: [mariadb]
volumes: {mariadb_data: {}, omeka_data: {}}
```

Image-specific facts (README at v4.2.1): installation runs only when `OMEKA_ADMIN_EMAIL`, `OMEKA_ADMIN_PASSWORD` and `OMEKA_SITE_TITLE` are all set; other variables: `OMEKA_ADMIN_NAME`, `OMEKA_TIMEZONE`, `OMEKA_LOCALE`, `OMEKA_THEMES`, `OMEKA_MODULES` (space-separated names), `OMEKA_CSV_IMPORT_FILE`, `OMEKA_BLUEPRINT` (+ `OMEKA_BLUEPRINT_ON_ERROR`: `abort`|`warn`, `OMEKA_BLUEPRINT_SKIP`), `DB_HOST/PORT/NAME/USER/PASSWORD`, `PRE_CONFIGURE_COMMANDS`, `POST_CONFIGURE_COMMANDS`. Tags: `4.2` follows the newest 4.2.x; `vX.Y.Z` pins one release; `develop` tracks the development branch. The image bundles a pinned `omeka-s-cli`; blueprint support depends on that CLI version.

- Development: `APPLICATION_ENV=development` (or `OPCACHE_ENABLE=0`) makes OPcache validate timestamps so mounted module code changes show immediately.
- Experimental SQLite mode (`DB_DRIVER=pdo_sqlite`) is for development, demos and CI only; modules with MySQL-specific SQL may fail, and blueprint deployment was documented as unsupported in that mode.
- Mount a module or theme under development read-write into `/var/www/html/modules/<Name>` (or `themes/`), then install it: `docker compose exec omeka-s omeka-s-cli module:install <Name>`.

## 4. Decision rules

- Secrets via environment from the shell, an `.env` file that is git-ignored, or Docker secrets; never in the compose file in version control.
- Do not run `docker compose down -v` (deletes volumes) or recreate the database container on an instance with data unless the user confirms.
- Back up the database and `files/` before upgrading the image tag; run `omeka-s-cli core:migrate` / the admin "Update database" step as needed after a core upgrade.
- Verify image provenance and licence before using third-party images in production.
- For custom images: multi-stage build, pin the Omeka S release and verify its checksum, no credentials in layers, `.dockerignore` for `.git` and local config.

## 5. Common mistakes

- Starting Omeka before the database accepts connections (use healthchecks or retries).
- Losing uploads because `files/` is not a volume.
- Mounting a module with wrong ownership so the web user cannot write.
- `latest` tags changing under a reproducible build.
- Editing code with OPcache timestamp validation disabled and wondering why nothing changes.

## 6. Verify

```bash
docker compose config -q                                  # compose file parses
docker compose up -d && docker compose ps
docker compose exec omeka-s omeka-s-cli core:status       # when the CLI is present
curl -fsS -o /dev/null -w '%{http_code}\n' http://localhost:8080/
```

Report which of these you ran, and clean up containers you started (`docker compose down` without `-v`, unless told otherwise).

## References

- [references/image-notes.md](references/image-notes.md)
