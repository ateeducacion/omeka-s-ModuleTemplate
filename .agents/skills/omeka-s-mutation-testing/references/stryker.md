# StrykerJS for Omeka S themes and module assets

StrykerJS (<https://stryker-mutator.io/docs/stryker-js/introduction/>, source <https://github.com/stryker-mutator/stryker-js>) mutates JavaScript and TypeScript and runs the project's own test runner. In Omeka S it applies to theme scripts (often `asset/js` or `asset/src`) and to module front-end code. PHP-only modules do not need it.

Verified for this skill on 2026-12-10 with `@stryker-mutator/core` 10.1.1 on Node.js 26 (npm `engines` says `>=22.0.0`), against a small disposable theme fixture (a disposable fixture kept in the skills project's own test suite). "Verified" means it was executed; "documented" means taken from upstream documentation and not run here.

## Packages and test runners

Install only what the detected runner needs, from the project's own package manager, as dev dependencies, with the **same version** for `core` and the runner plugin (the plugin's peer dependency pins `core`). Installing changes `package.json` and the lockfile: ask first.

| Runner | Plugin | Status |
| --- | --- | --- |
| Vitest | `@stryker-mutator/vitest-runner` (peer `vitest >= 2.0.0`) | verified with Vitest 5.1.2 |
| Jest | `@stryker-mutator/jest-runner` | verified with Jest 30.5.2 (CommonJS test) |
| Mocha | `@stryker-mutator/mocha-runner` (peer `mocha >= 7.2 < 13`) | verified with Mocha 11.8.0 (runner 10.1.1) and Mocha 12.0.3 (runner 10.2.0). **Runner 10.1.1 fails with Mocha 12** (see below) |
| TypeScript type checking | `@stryker-mutator/typescript-checker` | listed by Stryker, not run here |

Mocha 12.0.3 with `@stryker-mutator/mocha-runner` 10.1.1 fails to load the plugin although 12 is inside the declared peer range (reproduced again on 2026-12-19):

```text
WARN PluginLoader Error during loading "@stryker-mutator/mocha-runner" plugin:
  Cannot find module '.../node_modules/mocha/lib/cli/run-helpers'
ERROR Stryker ... Cannot find TestRunner plugin "mocha". In fact, no TestRunner plugins were loaded.
```

StrykerJS 10.2.0 fixes it ("mocha-runner: load mocha cli internals correctly up to v12"): the same project with `@stryker-mutator/core` and `mocha-runner` 10.2.0 and Mocha 12.0.3 ran to the end (7 killed, 3 survived). If you meet the error, run `npx --no-install stryker run --logLevel debug` to see the real load error, then propose updating both Stryker packages to 10.2.0 or newer, or use Mocha 11. Either changes `package.json` and the lockfile: ask first, and do not change the project's Mocha version without asking.

Package managers: only npm ran Stryker here. The configuration is the same with pnpm, Yarn or Bun. Run the **locally installed** binary with the project's manager and keep its lockfile. Forms that cannot download:

| Manager | Command prefix | Status |
| --- | --- | --- |
| npm | `npx --no-install stryker` | verified to refuse and install nothing when Stryker is missing |
| pnpm | `pnpm exec stryker` | documented (puts `node_modules/.bin` on `PATH`; `pnpm dlx` is the downloader) |
| Yarn (classic or Berry, also Plug'n'Play) | `yarn run stryker` | documented (`yarn dlx` is the downloader; `yarn run` resolves only the project's own dependencies) |
| Bun | `bun run stryker`, or `bunx --no-install stryker` | `bunx --no-install` verified to refuse when missing; `bun run` on a missing name fails with "Script not found" |
| any, with `node_modules` | `node_modules/.bin/stryker` | verified path form |

**Do not use** `npx stryker` without `--no-install`, `bunx stryker`, `pnpm dlx` or `yarn dlx`: they fetch a package when the binary is absent (and `npx stryker` once resolved to an unrelated package named `stryker`). `npm exec --no-install` is also not safe: npm 11.21.3 printed "Unknown cli config --install" and installed the missing package (`npm exec --no` and `npx --no-install` refuse). If the binary is missing, stop and ask before installing dependencies with the lockfile's manager (`npm ci`, `pnpm install --frozen-lockfile`, `yarn install --immutable`, `bun install --frozen-lockfile`; the last three flags are documented, not run here). Plugins named `@stryker-mutator/*` in `node_modules` are loaded automatically (verified with debug logging).

Module format: ESM (`"type": "module"`) with Vitest and CommonJS with Jest and Mocha were verified. Keep the project's format.

## Configuration

Verified `stryker.config.json` for a Vitest theme:

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "testRunner": "vitest",
  "mutate": ["asset/js/**/*.js", "!asset/js/**/*.test.js"],
  "ignorePatterns": ["reports", ".stryker-tmp"],
  "coverageAnalysis": "perTest",
  "reporters": ["clear-text", "json", "html"],
  "jsonReporter": { "fileName": "reports/mutation/mutation.json" },
  "htmlReporter": { "fileName": "reports/mutation/mutation.html" },
  "incremental": false,
  "concurrency": 2,
  "timeoutMS": 10000,
  "thresholds": { "high": 80, "low": 60, "break": null }
}
```

What each setting does (documented, and exercised above):

- **`mutate`**: globs of **production** files, with `!` exclusions. Excluding tests, generated bundles (`dist`, minified files), vendored libraries and `node_modules` is your job; the default only guesses `src` and `lib`. A mutation **range** can follow a file name: `asset/js/pagination.js:11-18` (verified).
- **`ignorePatterns`**: files that are **not copied to the sandbox** where tests run. Use it for big or irrelevant directories (images, `reports`, `.stryker-tmp`, fixture overlays), never for files your tests or runner configuration need. `node_modules` and `.git` are always ignored.
- **`coverageAnalysis`**: default `perTest` runs only the tests that cover each mutant and lets Stryker tell **Survived** from **NoCoverage**. It requires tests that can run independently and in random order. `all` and `off` are the other values.
- **`concurrency`**: number of workers. Start with 2. Raise it only when tests do not share files or ports. Without it Stryker starts one worker per logical CPU on machines with 4 or fewer, otherwise CPUs − 1 (`--help` says `cpuCount - 1`; the code and configuration docs say otherwise). Each worker runs the test command, and a runner that starts its own processes multiplies the load: `node --test` (for example through the `command` runner) runs test files in parallel processes by default, so add `--test-concurrency=1` to that command (verified to run files one at a time).
- **`timeoutMS`**: how long to wait for a test run. Timeouts count as detected, so keep it realistic and watch the timeout count.
- **`thresholds`**: `high`, `low` and `break`. `break` makes Stryker exit 1 when the score falls below it; `null` never fails. Set it from a measured baseline, in agreement with the user.
- **Reporters**: `json` writes the file the helper script reads; `html` is for people; `clear-text` prints the table. The JSON report stores statuses, not scores.

TypeScript projects keep their `tsconfig.json`; type checking of mutants needs the optional checker plugin, which was not run.

## Commands

| Goal | Command | Status |
| --- | --- | --- |
| Prove the setup without mutating | `npx --no-install stryker run --dryRunOnly` | verified |
| Full run | `npx --no-install stryker run` | verified |
| Incremental run | `npx --no-install stryker run --incremental` (default file `reports/stryker-incremental.json`, `--incrementalFile` to change) | verified |
| Force all mutants again | `npx --no-install stryker run --incremental --force` | verified |
| One file or a line range | `npx --no-install stryker run --mutate "asset/js/pagination.js:11-18"` | verified (a range is **partial**, see below) |
| Several worker processes | `-c 2` or `--concurrency 2` | from `--help` |
| Debug plugin or sandbox problems | `--logLevel debug` | verified |

**A range holds several mutants.** `file.js:11-18` mutated 11 mutants in the fixture, not one. To check that a particular survivor is now killed, find it in the range run's report by file, line, mutator and replacement (the summary script prints those and an exact original-versus-mutated pair) and look at its own status; the range's overall score proves nothing about it. The range run is also **not a project score**: pass `--partial` to the summary script.

Incremental mode (verified, rules documented at <https://stryker-mutator.io/docs/stryker-js/incremental/>): the first run says "No incremental result file found ... a full mutation testing run will be performed". A second run with nothing changed reported "32 of 32 mutant result(s) are reused". Documented reuse rules: a killed mutant is reused while its killing test still exists unchanged; a mutant that was not killed is reused while no new test covers it and no tests changed.

**Limits to respect:** Stryker only diffs the mutated files and the test files. It does not notice changes in other files, updated dependencies, environment variables, snapshots, or configuration, and static mutants get no test-change detection. After changing any of those, or when you need a number you will quote, run with `--force` (verified: it retests every mutant in scope and rewrites the incremental file). Do not compare an incremental run against a full run without saying so.

Sandbox: Stryker copies the project to `.stryker-tmp` and runs the tests there; add `.stryker-tmp/` and `reports/` to `.gitignore`.

## Reading the report

The JSON report (`schemaVersion` 1.0) has `files` (each with `source` and `mutants`), `thresholds`, `testFiles`, `config` and `framework`. Each mutant has `id`, `mutatorName`, `replacement`, `status`, `location` (1-based line and column, end column exclusive: checked against every mutant in the fixture), `coveredBy`, `killedBy` and `static`. `replacement` replaces only the mutated span, not the whole line, so the summary script slices that exact span from `source` to print `- original` / `+ mutated`; when a location is unusable it prints the line excerpt and says it is an excerpt, not an exact diff. Statuses: `Killed`, `Survived`, `NoCoverage`, `Timeout`, `RuntimeError`, `CompileError`, `Ignored`, `Pending`.

Score definitions (documented at <https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/>, and matching the verified runs: 19 killed, 10 survived, 3 no coverage gave 59.38 and 65.52):

```text
detected      = killed + timeout
covered       = detected + survived
valid         = detected + survived + no coverage      (runtime and compile errors are not valid)
mutation score         = detected / valid
score on covered code  = detected / covered
```

Ignored mutants do not count against the score but stay visible.

The summary script adds a **test-kill score**, killed / (killed + survived + no coverage), which leaves timeouts, runtime errors and compile errors out. A `Pending` mutant means the run did not finish, and a status the script does not know is reported and excluded: either makes the result not definitive.

## Suppressing a mutant (needs the user's approval)

```js
// Stryker disable next-line EqualityOperator: both branches return 1, the mutant is equivalent
```

Syntax (documented): `// Stryker [disable|restore] [next-line] <mutator list or all>[: reason]`. Always give the reason. Prefer listing the survivor as accepted in the report to scattering comments in production files.

## Omeka S notes

- Theme assets are usually built by Gulp or similar from a source directory; mutate the **source** files that the tests import, never the generated bundle in `asset/`.
- Code that needs `Omeka`'s `Common` JavaScript or the DOM of a rendered page is only as testable as your runner's environment (for example Vitest's `jsdom`). If a file cannot be exercised, report it as not testable with the current infrastructure rather than excluding it silently.
- Output-handling code (escaping, URL validation, `href` construction) belongs to the security tier of the triage. The verified fixture's URL helper accepts a protocol-relative `//host` link; a correct test for that exposes a production defect, which is reported, not patched.
