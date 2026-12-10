# Pest mutation testing (optional, only for projects already on Pest)

Pest has mutation testing built in from Pest 3 (documented at <https://pestphp.com/docs/mutation-testing>; source <https://github.com/pestphp/pest>). This skill uses **Infection by default** for PHPUnit-based Omeka S modules. Use this reference only when the detector reports `php.engine.recommended: "pest"`, which means the project already declares Pest 3 or newer and has no Infection setup.

Rules:

- Keep Infection when the project has it, even if Pest is installed too. Never run Infection and Pest in the same comparison cycle: their scores are defined differently and cannot be compared.
- Never upgrade Pest, add Pest, or rewrite PHPUnit test classes into Pest syntax just to enable mutation testing. Pest can run PHPUnit classes, but a project that has no Pest should use Infection.
- Keep any mutation configuration already present.
- No Pest report is parsed by this skill's summary script: no machine-readable Pest mutation report was verified, and parsing one from memory would be speculation. Read Pest's console output and report it in the same terms (engine, version, scope, counts, denominators), labelled as Pest's own score.

Labels below: **reproduced** (executed for this skill), **documented** (upstream docs or the wp-mutate skill's notes, not reproduced).

Reproduced with Pest 3.8.7 (PHPUnit 11.5.56, PHP 8.3.37 with PCOV, in Docker) against the same small module fixture used for Infection: 7 PHPUnit-class tests.

## Compatibility and coverage

- Mutation testing needs line coverage (PCOV or Xdebug in coverage mode). Without a driver Pest aborts (documented; wp-mutate reports `InvalidOption: Mutation testing requires code coverage to be enabled`). Not reproduced: the image used here has PCOV.
- Pest 1 and 2 have no `--mutate`. Do not upgrade them for this.
- **Only Pest 3.8.7 was run.** Composer's resolver, asked for newer lines on PHP 8.3 with the fixture's PHPUnit constraint, said (reproduced): Pest 4 requires `phpunit/phpunit ^12.3.5`, and Pest 5 requires PHP `^8.4`. The upstream docs (branch 5.x) list the same options as the 3.8.7 help, but Pest 4 and 5 were not executed here. Use the project's installed Pest and confirm each command with `vendor/bin/pest --help` first; do not change the PHPUnit or PHP version to reach a Pest line.
- Pest looks for a `tests/` directory in the working directory. A module that keeps its tests in `test/` (common in community modules) printed `Test directory "/app/tests/" not found` and ran nothing until `--configuration=test/phpunit.xml` was given together with an existing `tests/` directory or an explicit test path (reproduced). Do not create files in the project for this without asking; run in a scratch copy if needed.

## Commands

```bash
# Reproduced: run the suite through Pest first. It must pass before any mutation run.
vendor/bin/pest --configuration=test/phpunit.xml test

# Reproduced: scope by path (the scoping that works without covers()/mutates())
vendor/bin/pest --configuration=test/phpunit.xml --mutate --path=src --covered-only

# Reproduced: everything Composer's autoload map can reach (here: src/ only)
vendor/bin/pest --configuration=test/phpunit.xml --mutate --everything --covered-only

# Reproduced: fail below a score (exit code 1 when below)
vendor/bin/pest --configuration=test/phpunit.xml --mutate --path=src --covered-only --min=90

# Documented: one class, one mutant (same options as the original run)
vendor/bin/pest --mutate --class='MutationDemo\Acl\UploadPolicy'
vendor/bin/pest --mutate --id=5ec26a5f2fdb392d
```

Options listed by `pest --help` (reproduced as help text, not all run): `--parallel`, `--covered-only`, `--class`, `--path`, `--ignore`, `--everything`, `--min`, `--ignore-min-score-on-zero-mutations`, `--bail`, `--stop-on-untested`, `--stop-on-uncovered`, `--retry`, `--profile`, `--clear-cache`, `--no-cache`, `--id`.

Use the project's installed `vendor/bin/pest`. If it is missing, ask before running Composer.

## Reading the output

Pest prints `UNTESTED` for a mutant that the tests ran and did not notice (Infection: escaped, Stryker: survived), and `UNCOVERED` for a line no test executes. The wording trap runs both ways: Pest's "untested" does **not** mean "no test exists". Reproduced summary line: `Mutations: 7 untested, 5 uncovered, 15 tested` with `Score: 55.56%`, and `7 untested, 15 tested` with `Score: 68.18%` under `--covered-only`.

Pest's score is its own: tested / (tested + untested + uncovered), and with `--covered-only` the uncovered mutants are not generated. Quote it with its denominator and the flags, and never put it next to an Infection MSI.

## Scoping pitfalls

- **No scope, no mutants (reproduced).** `pest --mutate` with no `covers()`, `mutates()`, `--path`, `--class` or `--everything` printed the hint about filters, created nothing and exited 1. Treat "nothing created" as a setup failure, not a pass. The same holds for `No mutations created`.
- **Classes only.** Pest scopes by class (`covers(Foo::class)`, `mutates(Foo::class)`, `--class`). Procedural code with no class cannot be mutated by Pest (documented by wp-mutate; Infection scopes by directory and does reach it). Report how much of the scope that is.
- **`--everything` follows Composer's PSR-4 autoload** (documented by wp-mutate: with non-PSR-4 file names it created 0 mutants where `--path=` created 1203). Omeka S module code is usually PSR-4 under `src/`, but a root `Module.php` in the global namespace produced **no mutants** with `--path=Module.php --covered-only` (reproduced: `No mutations created`), so event wiring in `Module.php` is not measured by Pest here. Say so. Infection measures it.
- **`covers()` and `mutates()`** exist for Pest-style tests (documented). The PHPUnit-class suite in the fixture was mutated through `--path` without them.

## Parallel runs

wp-mutate reports two traps with `--parallel` (documented, from a WordPress plugin): `-d` ini flags such as `pcov.directory` do not reach the worker processes, so coverage is empty and the run reports 0 mutations; and mutants that time out are scored as killed, which can turn a real 60% into a reported 100%.

I could **not reproduce** either on this fixture: `php -d pcov.directory=. vendor/bin/pest ... --parallel` gave the same 7 untested and 15 tested as the serial run (68.18%) in 5.8 s against 23 s serial. That does not disprove it for other setups. Rule: establish the baseline serially, run `--parallel` once on the same scope, and adopt it only when the counts match exactly. Compare timeouts too.

## Equivalent mutants and suppression (documented)

`// @pest-mutate-ignore -- reason` on a line, or in a docblock for properties. Needs the user's approval and a written reason, like every suppression.

## Report additions

Say that Pest was used and why (the project already had it), its version, which flags and scope, whether it was serial, and that the score is not comparable with any Infection or Stryker number. List what Pest could not reach (procedural files, `Module.php`).
