---
compatibility: Needs an existing, passing test suite. PHP needs Composer, a line-coverage driver (PCOV or Xdebug) and an Infection release that matches the project's PHP version. JavaScript needs Node.js 22+ for StrykerJS 10 and a supported test runner. Docker is optional.
description: Apply mutation testing with Infection for PHP and StrykerJS for JavaScript or TypeScript in Omeka S modules and themes, then turn surviving mutants into stronger PHPUnit, Vitest, Jest or Mocha tests without changing production code. Use when asked to measure test effectiveness, find weak or missing assertions, prove that ACL, validation, quota or event wiring tests really fail when the code breaks, raise a mutation score (MSI), or triage escaped mutants. Not for creating a test suite from scratch, for non-Omeka S projects, or for load testing.
license: MIT (complete terms in LICENSE.txt)
metadata:
    author: omeka-s-contrib
    github-path: skills/omeka-s-mutation-testing
    github-ref: refs/tags/v0.2.1
    github-repo: https://github.com/omeka-s-contrib/omeka-s-skills
    github-repo-id: "1491147774"
    github-tree-sha: 6c542d753c30ecba7a73348d73f339e40164e6b8
    version: 0.2.1
name: omeka-s-mutation-testing
---
# Omeka S mutation testing

Mutation testing changes the code in small ways (a `<=` becomes `<`, a `return false` disappears) and re-runs the tests. A test run that still passes means the mutant **survived**: the line ran, but nothing asserted its behaviour. Line coverage says code executed. Mutation testing says whether the tests would notice if it broke.

This skill improves **tests**. It never edits production code.

## When to use

- Coverage looks healthy but regressions still reach users.
- You need evidence that permission checks, validation, upload or quota rules, settings and event wiring are really asserted.
- You want a measured, ratcheted test-quality number for a module or theme.

If there is no passing test suite, stop and say so: the first job is `omeka-s-testing`, not this one.

## Ground rules

1. Source code under test is read-only. Changes go to test files, and to mutation configuration only when the user agrees.
2. Do not install, upgrade or download anything, edit `composer.json`, `package.json` or a lockfile, or add CI without the user's approval. Say which command you propose and what it changes. Run only tools that are already installed in the project (see step 6).
3. Never run against a production instance or a shared database. Integration tests drop and recreate tables (see `omeka-s-testing`).
4. Do not weaken assertions, drop mutators, narrow the scope or add suppression comments just to raise a number.
5. Never report a score you did not measure. A report that was not produced, or zero mutants, is a failure to explain, not a result.
6. Do not loop automatically until a target score is reached. Work in a fixed scope and budget, then report what is left.

## Vocabulary and scores

Engines use different words. Report in these terms and keep the engine's native status next to them.

| Canonical | Infection | StrykerJS | Meaning |
| --- | --- | --- | --- |
| killed | killed | Killed | A test failed. This is the goal. |
| killed by static analysis | killed by static analysis | none (a type checker reports CompileError) | A tool, not a test, rejected the mutant. It says nothing about the tests. |
| survived | escaped | Survived | Tests ran the code and still passed. Strengthen an assertion. |
| not covered | not covered | NoCoverage | No test executes the line. Write a test first. |
| timeout | timed out | Timeout | Counted as detected, but a wall of timeouts is a false pass. |
| error | errored, syntax error | RuntimeError, CompileError | Infrastructure or invalid mutant. |
| ignored | ignored, skipped | Ignored | Excluded on purpose. List it. |

Give these scores per engine, each with its denominator, and never add Infection and Stryker together:

- **Mutation score** (Infection: MSI), the engine's own: detected over all counted mutants, not-covered ones included.
- **Covered-code score**, the engine's own: detected over mutants on covered lines only.
- **Test-kill score** (computed by this skill's summary script): killed by tests / (killed by tests + survived + not covered). Static-analysis kills, timeouts, errors and syntax errors are neither credit nor penalty, so it is the assertion-only view. Its covered variant leaves out not-covered mutants.

The engines treat errors differently. Infection counts errors, static-analysis kills and timeouts as detected (unless `timeoutsAsEscaped`/`--with-timeouts`). Stryker counts timeouts as detected and leaves runtime and compile errors out of the score. **By default Infection creates no mutants for lines that no test executes**, so a weak suite can show "100% mutation code coverage" and a flattering MSI. Run with `--with-uncovered` (verified: the same suite went from MSI 62.07 to 52.94) and **use it for every run you compare**, baseline and improved alike.

## Procedure

### 1. Detect the project

```bash
python3 skills/omeka-s-mutation-testing/scripts/detect_mutation_setup.py /path/to/project
```

(Use wherever this skill is installed.) The script is read-only and prints facts plus `blockers` and `notes`: Omeka S module or theme, PHP and JS test setups, installed Infection or Stryker, package manager, Docker services, local coverage drivers, git state. Read the notes before choosing anything. If you cannot run Python, inspect the same files by hand: `config/module.ini`, `composer.json`, `composer.lock`, `phpunit.xml*`, `infection.json5`, `package.json`, lockfile, `stryker.config.*`, `Makefile`, `docker-compose.yml`, `.github/workflows/*`.

Reuse the project's own commands (Makefile targets, `docker compose exec`, CI steps). Do not assume a directory layout, image or service name.

### 2. Gate on a reliable baseline

Stop and report the exact failing command if any of these fail:

1. The relevant tests pass unmutated. Record count and wall time. A red suite makes every mutant look killed.
2. A coverage driver works where the tests run (PCOV or Xdebug in coverage mode for PHP; the runner's own coverage for JS). Local and container PHP can differ.
3. The code you want to mutate is actually executed by those tests.
4. The tests do not depend on order or shared mutable state (re-run once; mutation runs execute tests many times).

When in doubt, prove the harness on **one class or one file** before going wide.

### 3. Fix the scope and the engine

PHP: Infection with the project's PHPUnit, by default. Use Pest's built-in mutation testing only when the project already runs Pest 3 or newer and has no Infection setup (the detector's `php.engine` says which); then follow [references/pest.md](references/pest.md). JavaScript or TypeScript: StrykerJS with the project's runner. PHP-only modules skip JavaScript and the other way round. Keep any existing mutation configuration. Never migrate or convert a suite to another framework to get a metric, and never run two engines on the same language in one comparison.

Mutate custom code that has behaviour: services, controllers and plugins, API adapters and representations, entities, forms, jobs, listeners, view helpers, media ingesters and renderers, validation and authorization code, theme and asset JavaScript. These are examples, so read the real tree.

- **Keep `Module.php`.** It holds event wiring, settings, install and upgrade logic. Infection can mutate it (verified), but its `source.directories` only takes directories, so use `.` with excludes (see [references/infection.md](references/infection.md)).
- **`.phtml` templates are not mutated** by Infection (verified) or Stryker. Report them as outside the measurement. Do not refactor production code to make them mutable; if logic buried in a template worries you, say so as a finding and leave any extraction to a separate change the user asks for.
- Exclude by default: Omeka S core and other modules when testing a module, `vendor/`, `node_modules/`, tests and fixtures, generated or minified bundles, translations, reports and caches.

Write down the exact scope and every exclusion in the report.

### 4. Pick the suite level

Fast, isolated tests (stubbed Omeka and Laminas classes, no database) are the right target. Core-integrated tests (`Omeka\Test\DbTestCase`, a database, active modules) can run for minutes per mutant. For those: use a disposable instance, run one worker, avoid reinstalling per mutant, and narrow the scope instead of silently excluding important code. Say which production code cannot be tested effectively with the current infrastructure. Details in [references/infection.md](references/infection.md).

### 5. Budget the run

Estimate mutants times the baseline time before the real run, treat it as approximate, and get approval above about 10 minutes or narrow it: one class (`--filter`), changed files (`--git-diff-lines`), or a mutation range for Stryker. Use 2 workers by default, never unlimited. A narrowed run is a partial result: label it so (step 7) and never compare it with a full run.

Budget the machine as well as the time. Both engines default to almost every core when no limit is set (Infection `--threads=auto`, Stryker `cpuCount - 1`, both from `--help`), and workers multiply:

- **Count nested processes.** Each worker runs the project's test command, and some runners start their own processes: `node --test` runs every test file in its own process, in parallel by default (verified: four one-second files took 1.1 s, and 4.3 s with `--test-concurrency=1`). Total processes are roughly workers × test files run in parallel per worker.
- **Add up every run on the machine.** Parallel agents, a second engine, the project's containers and the user's own work share the same cores and memory. Keep the total of all mutation workers at or below about half the logical CPUs (`nproc` on Linux, `sysctl -n hw.ncpu` on macOS), and run one engine at a time unless that budget allows more.
- **Watch the symptoms.** Load-induced timeouts are a sign of oversubscription, not of infinite loops (reproduced: 368 of 521 mutants in one file timed out at 4 Stryker workers × 3 parallel test files, and none did at 1 worker). Check memory before a long run (`free -m` on Linux, `memory_pressure` on macOS), keep the project's PHP `memory_limit` rather than lifting it, and lower priority with `nice` for long background runs.

### 6. Run

Commands are in [references/infection.md](references/infection.md) and [references/stryker.md](references/stryker.md). In short:

```bash
date +%s                                   # note it: summarize_mutation_report.py --run-started
# PHP, narrow first (installed binary only)
vendor/bin/infection --threads=2 --with-uncovered --filter=src/Service/Quota.php --logger-json=.infection/log.json
# JavaScript: the command from the detector's js.stryker_command
npx --no-install stryker run --dryRunOnly      # npm; pnpm exec stryker / yarn run stryker / bun run stryker otherwise
npx --no-install stryker run --incremental
```

Run only what is installed in the project. Check first that `vendor/bin/infection` (or `vendor/bin/pest`) or `node_modules/.bin/stryker` exists, using the detector. If it does not, stop and ask: the install is a dependency change. Never use a form that downloads on demand: `npx` without `--no-install`, `bunx`, `pnpm dlx`, `yarn dlx`, a downloaded phar, or `composer global`. (`npm exec --no-install` is not safe: it installed a package when tried.) Keep the project's package manager and lockfile.

### 7. Verify the harness before trusting a score

1. Mutants were generated (zero is a setup failure).
2. At least one mutant was killed by a failing **test**. Static-analysis kills do not count. If a well-tested file kills nothing, suspect the harness: wrong coverage path, tests not run, bootstrap missing.
3. Kills are not mostly timeouts or errors. Re-run with fewer workers and compare.
4. The report belongs to this run: it is complete (no pending or unknown mutants, counters agree) and not left over from a failed or interrupted run.

Then normalise the report:

```bash
python3 skills/omeka-s-mutation-testing/scripts/summarize_mutation_report.py .infection/log.json --root . --run-started 1760000000
python3 skills/omeka-s-mutation-testing/scripts/summarize_mutation_report.py reports/mutation/mutation.json --root . --run-started 1760000000 --partial
```

(`--run-started` is the `date +%s` value you noted; add `--partial` for a filtered, `--id`, git-diff or line-range run.) It prints counts, the engine's scores and the test-kill score with denominators, harness warnings and survivors by tier. The tier is a keyword heuristic over path, enclosing function and changed lines: check each one yourself. If it says **RESULT NOT DEFINITIVE** (pending or unknown mutants, counters that disagree, no usable denominator, a stale report, a partial run), do not quote the scores as a result: fix or re-run first, or report them as provisional with the reason. `--strict` makes that an exit code of 3.

### 8. Triage in this order

1. **Security**: ACL and permissions, ownership, site isolation, API authorization, CSRF, validation, output escaping, uploads and file access, query safety, quotas.
2. **Data integrity**: persistence and deletion, resource relationships, metadata and JSON-LD, import and export, install and upgrade, settings, transactions, storage accounting.
3. **Business logic**: branches, boundaries, comparisons, return values, exceptions, filtering, arithmetic, empty and null values.
4. **Event wiring**: listener registration, event names and priorities, service configuration and factories, adapter and controller interactions, jobs, module lifecycle.

For each significant survivor record location, mutator, original and mutated behaviour, and the test that would kill it. Patterns are in [references/triage.md](references/triage.md).

### 9. Improve the tests (only if the user authorised test changes)

For each actionable survivor:

1. Read the original code and the mutant diff.
2. Establish the **intended** behaviour from documentation, a requirement, an existing test or a public contract. If you cannot, report it as **needs human judgement**; do not assert whatever the code returns now.
3. Add or strengthen a test. Prefer behavioural assertions, boundaries, positive and negative cases, permission-denied cases, state changes and data providers, using the project's fixtures.
4. Run the new test against the **original** code. It must pass.
5. Re-run only that mutant (`--id=<id>` for Infection) and confirm it is now killed by an assertion. A Stryker range such as `file.js:11-18` contains several mutants: in the range run's report find the original mutant by line, mutator and replacement and confirm that one, not the range total.
6. Run the full relevant suite.

If a new, correct test fails on the original code, you found a production defect. Report it separately with a proposed fix and leave the code alone.

### 10. Equivalent mutants

Some survivors cannot be killed because the mutated code behaves identically (for example `<` to `<=` where both branches return the same value). Explain why before calling one equivalent. Suppression comments in source (`@infection-ignore-all`, `// Stryker disable next-line`) need the user's explicit approval and a written reason. Prefer listing them as accepted survivors in the report.

### 11. Ratchet and CI (opt-in)

Offer, never impose: `make mutation`, a package script, a manually triggered or scheduled workflow, JSON and HTML report artifacts, and a threshold set at the measured score rounded down (`--min-msi`, `--min-covered-msi`, Stryker `thresholds.break`). No arbitrary 80% or 100%. Prefer scheduled or changed-file runs over a full run on every pull request. Do not edit existing workflows without approval.

### 12. Report

Include: engine and version, test framework and version, Omeka S target version, environment (local or container), exact scope and exclusions, baseline results, initial and final scores (mutation, covered-code and test-kill) with denominators, counts by canonical status, security survivors, tests added or changed, **production files modified (expected 0)**, accepted equivalent mutants, timeouts and errors, runtime, report file locations, and anything not verified. Compare initial and final only if scope, mutators and engine configuration are the same, and for Infection only if both used `--with-uncovered`; note that adding tests can add mutants (a denominator can grow). Mark partial or not-definitive results as such.

## Omeka S traps

| Symptom | Likely cause and fix |
| --- | --- |
| Infection stops with `Class "Omeka\Module\AbstractModule" does not exist` | Infection reflects mutated files in its own process; the stubs are only loaded by PHPUnit's bootstrap. Set `"bootstrap"` in `infection.json5` to the test bootstrap. |
| Every mutant in `src/` appears twice | `source.directories` lists both `src` and `.`. Use one root. |
| `composer require --dev infection/infection` is refused | Composer blocks the plugin `infection/extension-installer`. Ask before allowing it in `config.allow-plugins`. |
| Composer cannot resolve Infection | `config.platform.php` in `composer.json` pins an old PHP. Older Infection releases support PHP 8.1; do not change the platform without asking. |
| Zero mutants, or 0% covered | Wrong coverage directory, no driver in the container, or the filter matches nothing. See [references/troubleshooting.md](references/troubleshooting.md). |
| MSI looks perfect on a thin suite | Uncovered lines were not mutated. Add `--with-uncovered`. |

## References

- [references/infection.md](references/infection.md): installation, `infection.json5`, commands, Docker, Omeka S layout, integration tests.
- [references/stryker.md](references/stryker.md): StrykerJS packages, configuration, runners, incremental runs, ranges.
- [references/pest.md](references/pest.md): Pest 3+ built-in mutation testing, only for projects that already use it: commands, scoping, pitfalls.
- [references/triage.md](references/triage.md): mutant kind to assertion, security patterns for Omeka S, equivalent mutants, what to report.
- [references/troubleshooting.md](references/troubleshooting.md): symptoms, causes and fixes, including the checks that distinguish real survivors from infrastructure problems.
