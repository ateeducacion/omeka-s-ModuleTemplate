# Troubleshooting mutation runs

Most failure modes of mutation testing produce a clean-looking run rather than an error. Treat the symptom, not the number.

How each row was established: **reproduced** means it happened while this skill was verified (Infection 0.35.15, StrykerJS 10.1.1, 2026-12-10); **documented** means it comes from upstream documentation or source and was not reproduced.

## Is it the tests, or the harness?

| Observation | Meaning | Next step |
| --- | --- | --- |
| Zero mutants generated | Setup failure, never a pass | Check scope (`source.directories`, `--filter`, `mutate` globs), that files are PHP/JS the engine can mutate, and (Infection) that the covered lines exist. A `.phtml` template yields no Infection mutants (reproduced). |
| Many survivors, but the suite is strong in other ways | A coverage path or bootstrap problem can hide kills | Break a line by hand and confirm a test fails. Run one class with `--filter` or `--mutate file:range` first. |
| Nothing is killed in a well-tested file | Mutants are not applied, or tests are not the ones that run | Check the bootstrap, the test config path, and that tests use the mutated copy (Stryker sandbox, Infection temp dir). |
| Nearly everything is a timeout or an error | Slow suite, workers fighting over a resource, or an infinite loop mutant | Fewer workers, larger timeout, narrower scope. Timeouts count as detected, so a score made of them is a false pass. |
| The machine slows down or runs out of memory during a run; timeouts rise as other work starts | Too many processes: workers × the test runner's own parallel processes, plus other runs or agents on the same machine (reproduced with Stryker and `node --test`) | Stop the runs you started, then re-run with fewer workers, `--test-concurrency=1` (or the runner's equivalent) and one engine at a time. Re-check timeouts at one worker before trusting them. |
| MSI looks perfect on a thin suite | Infection did not mutate lines that no test executes | Add `--with-uncovered` (reproduced: 62.07 became 52.94). |
| Score changed although only tests were added | New tests cover previously uncovered lines, so new mutants appear (reproduced: the fixture's weak suite had 29 mutants without `--with-uncovered` and 34 with it; the 5 extra sit on lines no test ran) | Compare with `--with-uncovered` on both runs, and quote denominators. |
| The summary says RESULT NOT DEFINITIVE | Pending or unknown mutants, counters that disagree, no usable denominator, a stale or partial report | Read the listed reasons. Re-run the whole scope with the same flags; do not quote the scores as a result. |
| A report exists but the last run failed or was interrupted | The tool did not write a new file, so the old one is still there. Infection writes its log at the end; Stryker may leave `Pending` mutants | Note `date +%s` before the run and pass it as `--run-started`, plus `--root`, so a leftover report is flagged as stale. |
| MSI is high but tests kill little | Static-analysis kills, errors or timeouts are counted as detected | Read the test-kill score and the counts by status. |

## PHP and Infection

| Symptom | Cause | Fix |
| --- | --- | --- |
| `infection/extension-installer contains a Composer plugin which is blocked` | Composer `allow-plugins` does not list it (reproduced) | Ask the owner, then allow `infection/extension-installer`. |
| Composer cannot install Infection | `config.platform.php` pins an old PHP, or the PHP in use is below the release's requirement | Releases that allow PHP 8.1 are 0.29.9 and older; newer ones need 8.2 or 8.3. Do not change the platform without approval. |
| `Class "Omeka\Module\AbstractModule" does not exist` | Infection reflects mutated files in its own process; Omeka classes only exist in the PHPUnit bootstrap (reproduced) | Set `"bootstrap": "test/bootstrap.php"` (the file PHPUnit uses) in `infection.json5`. |
| Each `src/` mutant appears twice | `source.directories` has both `src` and `.` (reproduced) | Use a single root. |
| Infection cannot find the PHPUnit configuration, or finds no tests | `phpunit.xml` is not at the project root | Set `phpUnit.configDir` (reproduced with `test`) or pass `--configuration` for Infection's own file. |
| No coverage driver | Neither PCOV nor Xdebug in coverage mode where the tests run | Install one in that environment; Xdebug needs `XDEBUG_MODE=coverage`. Check in the container, not on the host. |
| `Project tests must be in a passing state` with `PHPUnit reported an exit code of 143`, although PHPUnit alone passes | Infection stops the initial test run at the first line written to stderr (`InitialTestsRunner`, 0.35.15). Code under test that calls `error_log()`, or PHP notices printed to stderr, trigger it (reproduced with a renderer that logs each render) | Send the log elsewhere for the initial run only, without touching the code: `--initial-tests-php-options='-d error_log=/path/outside/the/repo.log'` (reproduced). Check what is written to stderr before silencing it. |
| Coverage is 0 for everything although tests pass | The driver watches the wrong directory (PCOV `pcov.directory`), or tests ran from another path | Align `pcov.directory` with the source root; pass it via `--initial-tests-php-options` (from `--help`). |
| Zero or all mutants escaped when tests mock global functions | Some function-mocking libraries rewrite code in a way mutants can bypass | Not reproduced here. Verify that a one-class run kills something before trusting any result. |
| `--skip-initial-tests` is rejected or finds nothing | It needs `--coverage` pointing to an existing directory with `coverage-xml` and `junit.xml` (the combination was reproduced working) | Produce both with PHPUnit first, or run without the option. |
| Tests pass by hand but Infection reports the initial test run failed | Infection runs PHPUnit with its own options and environment (documented) | Reproduce with the same command and environment, or use `--debug` and read the kept files. |
| Mutation of integration tests corrupts data | Shared database or files, parallel workers | One worker, a disposable database, restore fixtures. Never a shared or production database. |

## JavaScript and StrykerJS

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Cannot find TestRunner plugin "mocha". In fact, no TestRunner plugins were loaded` | The runner plugin failed to load (reproduced with Mocha 12.0.3 and `@stryker-mutator/mocha-runner` 10.1.1: missing `mocha/lib/cli/run-helpers`) | `npx --no-install stryker run --logLevel debug` shows the real error. Fixed in StrykerJS 10.2.0 (reproduced: runner 10.2.0 works with Mocha 12.0.3); Mocha 11.8.0 also worked. Updating either needs approval. |
| `No tests found` / dry run fails | `mutate` globs or test locations disagree; runner config not found in the sandbox | `npx --no-install stryker run --dryRunOnly`; check that config files your runner needs are not in `ignorePatterns`. |
| Thousands of files copied, slow start | Large directories reach the sandbox | Add them to `ignorePatterns` (not your sources or test config). |
| All mutants `NoCoverage` | `coverageAnalysis` is `perTest` or `all` but the runner reports no coverage, or tests import another copy of the code | Check the runner plugin supports coverage analysis; `--coverageAnalysis off` as a diagnostic only. |
| Surviving mutants that reappear after fixing | Incremental results were reused although config or dependencies changed (documented: only mutated and test files are diffed) | Re-run with `--incremental --force`. |
| Nothing is killed and every mutant survives, although the dry run passes and breaking a line by hand fails a test | The tests load the scripts with Node's `vm` (`runInNewContext`, `createContext`). Stryker's mutation switching reads the active mutant from `globalThis.process.env.__STRYKER_ACTIVE_MUTANT__`, and a `vm` context has no `process`, so no mutant is ever switched on (reproduced with StrykerJS 10.1.1 and the `command` runner: 0 of 113 killed) | Preload a harness-only shim with `NODE_OPTIONS=--require=<file>` in the test command that gives each new context `__stryker__ = { activeMutant: process.env.__STRYKER_ACTIVE_MUTANT__ }` (reproduced: 86 of 113 killed). Keep it outside the project and say so in the report. |
| Survivors in generated or vendored code | `mutate` is too broad | Exclude bundles, `dist`, minified files and libraries from `mutate`. |
| Score depends on random test order | Tests are not independent; `perTest` coverage assumes they are | Fix the tests or use `--coverageAnalysis all` knowingly. |

## Docker

| Symptom | Cause | Fix |
| --- | --- | --- |
| Works on the host, no coverage in the container | Container PHP has no driver | Install PCOV or Xdebug in that image, or use the project's coverage image. |
| Paths in the report do not exist locally | Report paths are container paths (`/app/...`) | Map the volume, or use `summarize_mutation_report.py --root`. |
| Permission errors writing reports | The container user cannot write to the mounted directory | Use a writable report directory, or run as the owner of the mount. |
| Different results host versus container | Different PHP or dependency versions | Run both mutation and baseline in the same environment and say which. |

## What to write down when it fails

The exact command, the working directory and environment (host or container, PHP or Node version), the error text, whether the baseline passed, and what you tried. Do not report a score from a run you do not trust; report the diagnosis.
