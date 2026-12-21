---
compatibility: Needs PHP 8.1+ (8.2+ for Omeka S 4.3) and Composer; integration tests need a dedicated MySQL or MariaDB database (the test bootstrap drops its tables).
description: Plan, write, and run tests for Omeka S modules and themes, including PHPUnit with Omeka\Test\DbTestCase or AbstractHttpControllerTestCase, stubbing Omeka and Laminas classes, the application/test database.ini, fixtures, PHP lint and coding standards, GitHub Actions for PHP, and Playwright browser checks. Use when adding, fixing or running tests for Omeka S code. Not for load testing or for testing non-Omeka PHP projects.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-testing
    github-ref: refs/tags/v1.0.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: 708a1b726ad87d16507af4ff4ff9cad31edde185
    version: 1.0.1
name: omeka-s-testing
---
# Omeka S testing

Choose the cheapest test that proves the change, and say honestly what was and was not run.

## When to use

Adding or fixing behaviour in a module or theme, setting up CI, reproducing a bug, or verifying a deployment.

## 1. Inspect first

- Existing setup: `test/phpunit.xml`, `phpunit.xml(.dist)`, `composer.json` (`require-dev`, `autoload-dev`), `Makefile` targets, `.github/workflows/*`.
- PHP version: PHPUnit and PHP versions must match what the module supports (core CI matrix: PHP 8.1 to 8.5 for 4.2, 8.2 to 8.6 for 4.3). Do not upgrade PHPUnit major versions just to run tests; use the version the project locks.
- Is a real Omeka S tree available (a checkout with `application/`, `vendor/`, a **dedicated** test database)? That decides the level below.

## 2. Pick the level

| Level | What it proves | Needs | Used by |
|---|---|---|---|
| A. Stubbed unit tests | Module logic, config shape, forms, listeners attached | PHP + Composer only; small stub classes for `Omeka\Module\AbstractModule`, `Messenger`, `Message`, Laminas interfaces | Community module template `ateeducacion/omeka-s-ModuleTemplate` (`test/Support/...`, `phpunit -c test/phpunit.xml`) |
| B. Core-integrated tests | Behaviour against real services, API, Doctrine, ACL | Omeka S tree with the module under `modules/`, MySQL/MariaDB test DB | Core's own suite (`application/test`, `Omeka\Test\DbTestCase`, `Omeka\Test\AbstractHttpControllerTestCase`) |
| C. Browser / E2E | Admin and public UI flows, JS | A running disposable instance, or the Playground; Playwright | Playground repo (`playwright.config.mjs`) |

Start at A for pure logic. Use B for anything touching the API, entities, permissions or controllers. Use C sparingly for flows only a browser can check.

## 3. Level A: stubbed unit tests

- Keep stubs minimal and in `test/Support/` mirroring the real namespaces; load them in `test/bootstrap.php` before the module's `Module.php`.
- Test: `getConfig()` returns the expected keys, `attachListeners()` attaches the expected identifiers/events, `handleConfigForm()` persists and normalises settings, `install/uninstall` side effects through stubbed services.
- Stubs can drift from the real API. Re-check signatures against the target Omeka S version when it changes.

## 4. Level B: core-integrated tests

Facts from core source (`application/src/Test/*`, `application/test/bootstrap.php`, core CI):

- Tests extend `Omeka\Test\DbTestCase` (each test runs in a transaction that is rolled back) or `Omeka\Test\AbstractHttpControllerTestCase` (controller dispatch).
- Connection settings come from `application/test/config/database.ini` (copy `database.ini.dist`; keys `user`, `password`, `dbname`, `host`).
- **The test bootstrap drops every table in that database and reinstalls the schema.** Use a dedicated empty database such as `omeka_test`, never a real instance's database. Confirm the `dbname` before running anything.
- Core CI creates the database, rewrites `database.ini` with `sed`, then runs PHPUnit from `application/test` with the project's PHPUnit config. Mirror that in CI for modules: install Omeka S, place the module in `modules/`, point tests at it.

Write tests that use the real API (`$services->get('Omeka\ApiManager')`) to create fixtures. To assert permissions, sign in as different roles **and** rebuild `Omeka\Acl` first: the test application built its ACL while installing, when every privilege is allowed, so without the rebuild an ACL assertion proves nothing (see `references/test-patterns.md`).

## 5. Level C: browser checks

- Prefer a disposable instance (Docker, `omeka-s-cli core:install` on an empty DB) or the Playground with a Blueprint that provisions modules, users and sample content (`omeka-s-playground`, `omeka-s-blueprints`).
- Keep selectors on roles/labels, not generated ids. Log in with a seeded test user; never use real credentials.
- Do not claim browser tests ran if you only linted the spec files.

## 6. Quality gates

```bash
find . -name '*.php' -not -path './vendor/*' -print0 | xargs -0 -n1 php -l   # syntax
vendor/bin/phpunit -c test/phpunit.xml                                         # project config path may differ
vendor/bin/phpcs . --standard=PSR2 --extensions=php --ignore=vendor/,node_modules/   # if the project uses PHPCS
```

Core ships `.php-cs-fixer.dist.php` (PSR-2 based); several community modules use PHPCS with `--standard=PSR2`. Follow what the project already enforces; do not add a second formatter.

## 7. CI sketch (GitHub Actions)

Use `shivammathur/setup-php` for PHP, `composer install --no-interaction --prefer-dist`, a MySQL/MariaDB service for level B, least-privilege `permissions: contents: read`, and no secrets in pull-request jobs. Pin third-party actions to a version tag or commit SHA following the repository's policy.

## 8. Common mistakes

- Running level B tests against a database that holds real data (they wipe it).
- Mixing PHPUnit major versions between local and CI.
- Fixtures that hardcode property/class ids (they differ by install); look them up by term.
- Tests that depend on execution order or leftover state.
- Reporting "tests pass" without saying which suite and which PHP version.

## 9. Verify

State: commands run, PHP/PHPUnit versions, database used, pass/fail counts, and anything not run (for example browser tests) with the reason.

## When the tests already exist

To measure whether they really catch regressions (surviving mutants, weak or missing assertions), see the `omeka-s-mutation-testing` skill if it is installed: Infection for PHPUnit, StrykerJS for JavaScript. It starts from a passing suite and only changes tests.

## References

- [references/test-patterns.md](references/test-patterns.md)
