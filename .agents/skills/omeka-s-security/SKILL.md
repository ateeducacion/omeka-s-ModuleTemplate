---
description: Review and harden Omeka S modules, themes, and deployments, including ACL and permissions, API access, user input, forms and CSRF, XSS escaping in .phtml templates, SQL and Doctrine queries, file uploads and media ingesters, API keys, config/database.ini, and file permissions. Use when auditing or writing Omeka S code that handles users, input or files, or when asked for a security review of an Omeka S extension or install.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-security
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: a3767a5e88df651f9fb8b053856ce3bb6f0b66a7
    version: 1.0.1
name: omeka-s-security
---
# Omeka S security

Checklist-driven review and secure-by-default patterns for Omeka S code and installations. This skill does not replace a professional audit.

## When to use

Reviewing a module or theme, adding controllers/API endpoints/forms/uploads, handling user-supplied data, configuring a production instance.

## 1. Inspect first

- Identify the target Omeka S version and PHP version; check whether upgrades fix known issues (read the release notes at <https://github.com/omeka/omeka-s/releases>).
- List entry points: controllers and routes (`module.config.php` `router`, `controllers`), API adapters, event listeners that read request data, forms, jobs, view templates, file handling.
- Trace each input from request to sink (template output, SQL/DQL, filesystem, HTTP client, shell, `unserialize`, `eval`, `include`).

## 2. Authorization (ACL)

Facts from core (`Omeka\Permissions\Acl`, `Omeka\Service\AclFactory`, `Omeka\Mvc\MvcListeners`):

- Roles: `global_admin`, `site_admin`, `editor`, `reviewer`, `author`, `researcher` (modules may add roles).
- Controllers, API adapters and entities are ACL resources. On dispatch, core checks `userIsAllowed(controller, action)` and throws `PermissionDeniedException` when denied. **A controller that is not a registered ACL resource is allowed through** (so it can 404), therefore register your controllers in the `controllers` config and add explicit rules.
- Check permissions in code with the `userIsAllowed` controller plugin / view helper, `$services->get('Omeka\Acl')->userIsAllowed($resource, $privilege)` (current user) or `->isAllowed($user, $resource, $privilege)` (any user), or `$representation->userIsAllowed($privilege)` on a resource representation (official ACL docs); API calls (`$api->create/update/delete`) enforce the ACL themselves, raw SQL does not.
- Hiding a menu item or button is not authorization. Every state-changing action needs a server-side check.
- Do not widen privileges for anonymous users unless the feature is intentionally public; document it.

## 3. Output escaping (XSS)

- Escape every dynamic value in `.phtml` with `$this->escapeHtml()` (HTML text), `escapeHtmlAttr()` (attributes), `escapeJs()`/`escapeUrl()` as the context requires. Metadata values come from users and imports: treat them as untrusted.
- Core renders property values through representation helpers (`$resource->displayValues()`, `$value->asHtml()`) that escape; do not bypass them with raw `echo`.
- Raw HTML is legitimate only where the feature is rich text (page blocks, `HtmlTextarea` fields) and the content comes from trusted editors; do not echo it from lower-privilege input.
- Never build JavaScript or inline event handlers from request data.

## 4. CSRF and forms

- Core registers a `form_elements` initializer, `Omeka\Form\Initializer\Csrf` (see `application/config/module.config.php`), so forms obtained from the form element manager (`$services->get('FormElementManager')->get(MyForm::class)`, with the form registered under `form_elements`) get a CSRF element. A form built with `new MyForm()` does not. Obtain forms through the manager and validate with `$form->isValid()` before acting; do not read `$_POST` directly.
- State changes must not happen on GET.
- API requests authenticated by key are not CSRF-bound; protect keys instead.

## 5. Database

- Use Doctrine query builder parameters (`$qb->createNamedParameter(...)`) or `Connection::executeStatement` with bound parameters. Never concatenate request data into SQL/DQL.
- In API adapters, filter in `buildQuery()` using named parameters (core does).
- Escape `LIKE` wildcards when searching user text (core escapes `\`, `%`, `_`).
- Migrations in `install()` and `upgrade()` should use constants, not user input.

## 6. Uploads and files

- Use core's upload pipeline (`Omeka\File\Uploader`, media ingesters) rather than moving files yourself. The allowed extension/media-type checks (`Omeka\File\Validator`) run when the `TempFile` goes through `mediaIngestFile()` (media ingesters) or the asset adapter; `Uploader` itself only moves the upload to a temp file, so a module that stores an uploaded file itself must call `Omeka\File\Validator::validate()`.
- Never trust client-provided file names or MIME types; do not write uploads into web-served paths with executable extensions.
- Fetching remote URLs (ingesters, importers): validate scheme and host; avoid following redirects to internal addresses (SSRF). From Omeka S 4.3.0, get the non-shared `Omeka\HttpClientNoPrivate` service instead of `Omeka\HttpClient` for URLs from users or remote data: it refuses requests to private and reserved IP ranges (core uses it for the URL downloader, IIIF and oEmbed ingesters, and the RDF vocabulary importer). On 4.2.x it does not exist; check the version before relying on it.

## 7. Secrets and configuration

- `config/database.ini` and `config/local.config.php` hold credentials: not in version control, not world-readable, not served by the web server.
- API keys (`key_identity`/`key_credential`) are passwords: keep them out of repositories, logs and URLs shared with others; revoke when done. On 4.3.0+ send them in an `Authorization: Basic` header rather than the query string, so they stay out of access logs.
- Production: HTTPS, strong admin passwords, no default `admin@example.com`/`admin` account (set credentials at install), `files/` writable only as needed, PHP `display_errors` off, regular core and module updates, backups, non-privileged service user.
- Do not store secrets in Blueprints used outside demos.

## 8. Module-specific risks

- Never `eval`, `unserialize` untrusted data, or `include` a path built from input.
- Avoid shelling out; if unavoidable, use argument arrays and `escapeshellarg`.
- Treat imported data (CSV, JSON-LD, RDF, OAI-PMH) as hostile: validate and escape on output.
- Jobs run with the job owner's permissions; do not let them elevate.

## 9. Review output format

List findings as: severity (high/medium/low), location (`file:line`), what an attacker can do, minimal fix. Distinguish verified issues from suspicions. Do not run exploit code against instances you do not own or have not been authorised to test. Report vulnerabilities in Omeka S core privately (see the Omeka S security policy) instead of in public issues.

When you fix a finding, leave a check that fails if it comes back: a test that renders the view or calls the controller with hostile input, or, where no test harness exists, a CI step that greps for the unsafe pattern.

## 10. Verify

```bash
grep -rnE 'echo \$_(GET|POST|REQUEST)|eval\(|unserialize\(|shell_exec|passthru|system\(|exec\(' --include='*.php' --include='*.phtml' .
grep -rnE '<\?php echo \$[a-zA-Z_]+;|<\?= *\$[a-zA-Z_]+ *\?>' --include='*.phtml' .   # unescaped output candidates
```

These are starting points for manual review, not proof of a flaw or its absence.

## Proving the controls are tested

Passing tests do not prove that authorization, validation or escaping is asserted. The `omeka-s-mutation-testing` skill (if installed) mutates ACL, permission, validation and output-handling code and shows which controls no test would notice breaking; it never changes production code.

## References

- [references/review-checklist.md](references/review-checklist.md)
