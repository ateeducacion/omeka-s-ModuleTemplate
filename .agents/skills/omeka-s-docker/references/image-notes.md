# erseco/alpine-omeka-s notes

Source: repository README at commit d4d16aa (latest release v4.2.1). Project-specific conventions, not Omeka S standards.

- Base: `erseco/alpine-php-webserver`; PHP-FPM `ondemand`; non-privileged user; logs to STDOUT; multi-arch.
- Build args: `OMEKA_VERSION` (tag or `develop`), `OMEKA_CLI_VERSION`, `OMEKA_CLI_SHA256` (build fails on mismatch).
- Data volume: `/var/www/html/volume` (uploads, SQLite file when used).
- PHP/Nginx tunables as env: `memory_limit`, `upload_max_filesize`, `post_max_size`, `client_max_body_size`, `max_execution_time`.
- Blueprint flow: Omeka installed from `OMEKA_*` variables first, then `omeka-s-cli blueprint:deploy --skip core --force`, on every start; the Blueprint `install` block is ignored; `x-playground` is ignored.
- Management inside the container: `docker compose exec omeka-s omeka-s-cli module:list`.
