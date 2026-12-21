# erseco/alpine-omeka-s notes

Source: repository README and Dockerfile at commit 907f34e (latest release v4.3.0). Project-specific conventions, not Omeka S standards.

- Base: `ghcr.io/erseco/alpine-php-webserver:3.25-php84` (a floating tag, so rebuilds pick up PHP fixes); PHP-FPM `ondemand`; non-privileged user; logs to STDOUT; multi-arch.
- Build args: `OMEKA_VERSION` (tag or `develop`), `OMEKA_CLI_VERSION`, `OMEKA_CLI_SHA256` (build fails on mismatch).
- No MariaDB/MySQL client tools are installed, so Omeka-S-Cli `db:export`/`db:import` need a derived image with `mariadb-client`. Runs as `nobody` with `HOME=/tmp`.
- Data volume: `/var/www/html/volume` (uploads, SQLite file when used).
- PHP/Nginx tunables as env: `memory_limit`, `upload_max_filesize`, `post_max_size`, `client_max_body_size`, `max_execution_time`.
- Blueprint flow: when `OMEKA_ADMIN_EMAIL`, `OMEKA_ADMIN_PASSWORD` and `OMEKA_SITE_TITLE` are all set, the image installs Omeka from them and ignores the Blueprint `install` block. Otherwise the Blueprint's core phase installs Omeka (title, locale, timezone from `install`, administrator from `install.admin`, overridden by the `OMEKA_ADMIN_*` variables); an administrator password is required, or nothing is installed. Once installed, every start runs `omeka-s-cli blueprint:deploy --skip core --force`; a Blueprint never resets an installed instance. `OMEKA_BLUEPRINT_SKIP` skips phases. `x-playground` is ignored.
- The CLI prints the administrator password while it installs Omeka S, so it ends up in the container log.
- SQLite (experimental): `DB_DRIVER=pdo_sqlite`, file at `DB_SQLITE_PATH` (default `/var/www/html/volume/db/omeka.db`); core is patched at build time from the ateeducacion/omeka-s fork; no SQLite to MySQL migration.
- Management inside the container: `docker compose exec omeka-s omeka-s-cli module:list`.
