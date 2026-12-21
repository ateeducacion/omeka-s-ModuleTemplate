# Infection for Omeka S modules

Infection is the PHP mutation testing framework (<https://infection.github.io/>, source <https://github.com/infection/infection>). It runs the project's existing PHPUnit suite against mutated copies of the source.

Verified for this skill on 2026-12-10 with Infection 0.35.15, PHPUnit 11.5.58, PHP 8.3.37 with PCOV in Docker, against a small disposable Omeka S module fixture (a disposable fixture kept in the skills project's own test suite). Everything marked "verified" was executed; items marked "from `--help`" were read from the installed binary's help but not run; items marked "documented" come from upstream documentation.

## Compatibility

- **PHP and Infection versions.** From Packagist (checked 2026-12-10): Infection 0.32.7 and later (0.33+ and 0.35.x included) require PHP `^8.3`; 0.29.10 to 0.32.6 require `^8.2`; 0.29.9 and older down to 0.26.x allow `^8.1`. Omeka S 4.0 and 4.1 run on PHP 7.4+, 4.2 on 8.1+, 4.3 on 8.2+, so a module that still runs on PHP 8.1 may have to use an older Infection, and the project's own `config.platform.php` decides what Composer can resolve. Let Composer choose; do not force a version.
- **`config.platform.php`.** Several community modules pin a low platform (for example `7.4`) to keep dependencies installable on old servers. That prevents resolving any current Infection. Changing it alters the whole dependency set: ask first, or run mutation testing in a separate environment.
- **PHPUnit.** Verified only with PHPUnit 11.5. Other versions work if Infection's own support matrix covers them; confirm with the installed `vendor/bin/infection --help` and a one-class run.
- **Coverage driver.** Infection needs line coverage from PCOV or Xdebug (in coverage mode). It prints which one it found ("You are running Infection with PCOV enabled"). With Xdebug use `XDEBUG_MODE=coverage`.

## Install (needs the user's approval)

Only when `vendor/bin/infection` is missing, and only after the user agrees, because it changes `composer.json` and `composer.lock`. Never fetch a phar or run a global Infection instead; if the project already declares it, install from its lockfile (`composer install`) after approval rather than `composer require`.

```bash
composer require --dev infection/infection
```

Verified: with a non-interactive Composer this fails until the plugin is allowed, because Infection ships `infection/extension-installer`:

```text
infection/extension-installer contains a Composer plugin which is blocked by your allow-plugins config.
```

Allowing a Composer plugin is a security decision for the project owner. If they agree, add to `composer.json`:

```json
"config": {
    "allow-plugins": {
        "infection/extension-installer": true
    }
}
```

Several Omeka S modules already have an `allow-plugins` entry for `omeka/composer-addon-installer`; keep it.

## `infection.json5`

A configuration verified on an Omeka S module layout (`Module.php` and `src/` at the root, tests under `test/` with stubs):

```json5
{
    "$schema": "vendor/infection/infection/resources/schema.json",
    "source": {
        "directories": ["."],
        "excludes": ["vendor", "test", "tests", "config", "view", "asset", "language", ".infection", "build"]
    },
    "phpUnit": { "configDir": "test" },
    "bootstrap": "test/bootstrap.php",
    "logs": {
        "json": ".infection/infection-log.json",
        "text": ".infection/infection.log"
    },
    "mutators": { "@default": true },
    "timeout": 10
}
```

Why each Omeka S specific choice:

- **`"directories": ["."]` with excludes.** `source.directories` takes directories, not files, so the only way to mutate the root `Module.php` together with `src/` is to use the module root and exclude what you do not want. Listing `src` **and** `.` makes every `src` mutant appear twice (verified).
- **`"bootstrap"`.** Infection reflects over the classes of each mutated file in its own process. `Module.php` extends `Omeka\Module\AbstractModule`; if that class only exists in your PHPUnit stubs, Infection fails with `Class "Omeka\Module\AbstractModule" does not exist` (verified). Point `bootstrap` at the same bootstrap PHPUnit uses.
- **`phpUnit.configDir`.** Modules often keep `phpunit.xml` in `test/` (verified with `test/phpunit.xml`). Use `phpUnit.configDir` for the folder, or `phpUnit.customPath` for the PHPUnit binary.
- **Excludes.** `source.excludes` names directories relative to the source roots (verified for `vendor`, `test`, `config`, `.infection`). Add generated code and translations of your module.
- **Reports.** `logs.json` is the machine-readable report the helper script reads; `logs.text` is for people. Logs go under `.infection/` (ignore it in git). Both are in `--help` as `--logger-json` and `--logger-text`.
- **Mutator profiles.** Verified names from the source: `@arithmetic`, `@boolean`, `@cast`, `@conditional_boundary`, `@conditional_negotiation`, `@default`, `@equal`, `@extensions`, `@function_signature`, `@identical`, `@loop`, `@nullify`, `@number`, `@operator`, `@regex`, `@removal`, `@return_value`, `@sort`, `@unwrap`. Start with `@default`. Disabling a mutator to raise a score is not allowed; narrowing profiles only to cut runtime needs the user's agreement and goes in the report.
- **Thresholds.** `minMsi` and `minCoveredMsi` in the file, or `--min-msi` and `--min-covered-msi` on the command line. Set them from a measured baseline, not a round number.

## Commands

All run from the module root (or inside the project's test container). Options checked against `vendor/bin/infection --help`; "verified" ones were executed.

| Goal | Command | Status |
| --- | --- | --- |
| Narrow first run | `vendor/bin/infection --threads=2 --no-progress --with-uncovered --show-mutations=20` | verified |
| One file or class | `--filter=src/Acl/UploadPolicy.php` (comma separated list allowed) | verified (7 mutants) |
| Only changed lines | `--git-diff-lines --git-diff-base=main` (needs a git repository; `--git-diff-filter=AM` for whole changed files) | verified |
| Re-run one mutant | `--id=<mutant id from the JSON log>` (repeat for several) | verified (1 mutant) |
| Reuse a coverage run | `phpunit --coverage-xml=build/coverage/coverage-xml --log-junit=build/coverage/junit.xml`, then `infection --coverage=build/coverage --skip-initial-tests` | verified |
| Include uncovered code | `--with-uncovered`. **Use it on every run you compare** (baseline and improved) | verified |
| Text and JSON reports | `--logger-text=PATH --logger-json=PATH` | verified |
| Fail below a score | `--min-msi=N --min-covered-msi=M` | from `--help` |
| Treat timeouts as escaped | `--with-timeouts` (`timeoutsAsEscaped` in config) | from `--help` |
| Faster, per-test selection | `--only-covering-test-cases` | from `--help` |
| Debug the harness | `--dry-run`, `--noop`, `--debug` | from `--help` |

Notes:

- **Do not use unlimited parallelism.** `--threads=2` is the default recommendation. Without the option Infection uses `auto` and lets itself choose the count, and `max` uses every core but one (both from `--help` of 0.35.15), so always pass `--threads`. Raise it only when tests do not share files or a database, and count every other run on the same machine.
- **Reusing coverage.** `--skip-initial-tests` requires `--coverage`. It is only valid while the source and tests have not changed since that coverage was produced.
- **A mutant id is only valid while the source is unchanged** (`--help`: "If source code is changed, can be invalidated"). Verified: after adding tests, every id from the earlier run was still present in the later run, so you can re-run a survivor by id after strengthening a test. Editing the source invalidates ids.
- **Escaped mutants on screen.** `--show-mutations` prints the diff of escaped mutants (and non-covered ones in verbose mode).

### What the JSON log contains (verified)

Top level keys: `stats`, `escaped`, `timeouted`, `killed`, `killedByStaticAnalysis`, `errored`, `syntaxErrors`, `uncovered`, `ignored`. Each mutant has `id`, `mutator` (`mutatorName`, `originalSourceCode`, `mutatedSourceCode`, `originalFilePath`, `originalStartLine`), `diff` and `processOutput`. `originalSourceCode` is the **whole original file**, not just the mutated statement. `stats` has `totalMutantsCount`, `killedCount`, `notCoveredCount`, `escapedCount`, `errorCount`, `timeOutCount`, `msi`, `mutationCodeCoverage`, `coveredCodeMsi` and more.

How the scores are defined (verified in `src/Metrics/Calculator.php` and `MetricsCalculator.php`):

```text
tested        = total - skipped - ignored
MSI           = (killed + killed-by-static-analysis + errors + syntax errors [+ timeouts]) / tested
covered MSI   = same numerator / (tested - not covered)
mutation code coverage = (tested - not covered) / tested
```

Timeouts are in the numerator unless `timeoutsAsEscaped` is set.

`killedCount` is mutants killed by tests; `killedByStaticAnalysisCount` is separate (it needs a configured static analysis tool, which was not run here: the key and the formula were read from `src/Reporter/JsonReporter.php` and `Calculator.php`). The MSI above credits static-analysis kills, errors and timeouts alike. For a view of the tests only, the summary script also reports a **test-kill score**: killed by tests / (killed by tests + escaped + not covered), with the covered variant leaving out not-covered mutants. Reproduced on the weak fixture: MSI 52.94 and test-kill 52.94 (nothing but tests kills there, and no static analysis tool was configured), so the two only diverge when static analysis, errors or timeouts exist.

### Comparable runs

A before and after comparison needs the same scope and flags: the same `source.directories` and excludes, the same mutators, thresholds and `--threads`, the same `timeout`/`--with-timeouts` setting, **`--with-uncovered` on both**, no `--filter`, `--id` or `--git-diff-*` on either (a narrowed run is partial, not a project score). Reproduced on the fixture with `--with-uncovered` and identical flags and configuration on both runs: weak 34 mutants, MSI 52.94, covered MSI 62.07; improved 34 mutants, 33 killed, MSI 97.06. The same weak suite without the flag has only 29 mutants and MSI 62.07, so a comparison that mixed the two would claim a smaller gain than was made, and one that left the flag off on both sides would hide that the first improved suite still never ran a whole listener (3 uncovered mutants: with the flag its MSI was 88.24, without it 96.77).

## Docker and Docker Compose

Use the container the project already runs its tests in. Do not invent a service name: read `docker-compose.yml` or the Makefile, and `detect_mutation_setup.py` lists the services.

```bash
docker compose exec <test-service> vendor/bin/infection --threads=2 --with-uncovered --filter=src/Service/Quota.php
# or, without compose, with a one-off container that has the module mounted
docker run --rm -v "$PWD":/app -w /app <php-image-with-pcov> vendor/bin/infection --threads=2
```

Checks that prevent confusing results:

- The coverage driver must exist **in the container** (`php -m | grep -i -E 'pcov|xdebug'`); the host PHP is irrelevant.
- Run Composer and Infection in the same PHP version that runs the tests. A different version changes which Infection release Composer picks.
- Mutated files, coverage paths and the PHPUnit bootstrap must all resolve inside the container. Report paths in JSON are container paths (for example `/app/src/...`); the helper script's `--root` option shortens them.
- Infection writes a temporary directory (the `tmpDir` setting) and the reports you configured. Keep the working tree clean beforehand so the only changes you see are yours.

## Isolated tests and Omeka S integration tests

Module test suites come in two kinds (see the `omeka-s-testing` skill):

- **Stubbed unit tests** (small stand-ins for `Omeka\Module\AbstractModule`, `Messenger` and Laminas interfaces, no database). Fast and deterministic: mutate these by default. This is the layout used by the community module template.
- **Core-integrated tests** (`Omeka\Test\DbTestCase`, `AbstractHttpControllerTestCase`, a MySQL or MariaDB test database). Slow, stateful, and the core bootstrap **drops tables**.

For integration code:

1. Use a disposable Omeka S instance and a dedicated empty test database. Confirm the `dbname` before starting. Never use a production or shared database.
2. Run **one** worker (`--threads=1`) unless each worker has its own database and its own writable directories (files, logs, cache). Isolation is the project's responsibility; if it is not guaranteed, do not parallelise.
3. Do not reinstall Omeka S per mutant. Use the transaction rollback that `DbTestCase` provides or restore fixtures in `setUp`.
4. Make fixtures deterministic (look up ids by term, not by number).
5. Prefer asserting business logic with fast isolated tests and keep integration tests for wiring. If the integration suite is too slow, narrow the scope (`--filter`, `--git-diff-lines`) rather than silently excluding important production code, and list code that the current infrastructure cannot test effectively.

## Lists to keep in the report

Scope (`source.directories` plus excludes and any `--filter`), PHP and PHPUnit versions, Infection version, driver, `--threads`, `timeout`, mutator profiles, whether `--with-uncovered` was used, exit status, and the report paths.
