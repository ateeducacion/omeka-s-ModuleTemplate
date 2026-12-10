# Triaging surviving mutants in Omeka S code

A survivor tells you which line lacks an assertion. It does not tell you what the assertion should say. Derive that from intended behaviour: documentation, a requirement, an existing test's stated intent, the function's contract, or the Omeka S behaviour you can verify in the target version's source.

If you cannot establish intent, report the survivor as **needs human judgement**. Do not assert whatever the code returns today. That kills the mutant, tests nothing, and breaks on the next legitimate change.

## Mutant kind to the assertion that kills it

Names differ between engines. The Infection mutator names below exist in the Infection source (checked against `src/Mutator` on 2026-12-10); the Stryker names in parentheses are the ones seen in the verified runs. The full lists are in each project's mutator documentation.

| Mutant | What its survival proves | Assertion that kills it |
| --- | --- | --- |
| `LessThanOrEqualTo`, `LessThan`, `GreaterThan`, `GreaterThanOrEqualTo` (Stryker `EqualityOperator`) | No test sits on the boundary | Test exactly at the limit, one below and one above |
| `Plus`, `Minus`, `Multiplication`, `Division`, `Increment`, `Decrement` | The computed value is never checked exactly | Assert the exact result with inputs where the operators differ |
| `IncrementInteger`, `DecrementInteger` | A constant (limit, priority, default) is never asserted | Assert the value or its observable effect |
| `ReturnRemoval`, `TrueValue`, `FalseValue`, `IfNegation`, `Ternary` (Stryker `BlockStatement`, `ConditionalExpression`) | A branch outcome or return path is not asserted | Assert the result of every branch, especially the denial path |
| `LogicalAnd`, `LogicalOr`, `LogicalNot` and their negation variants | Only one combination of conditions is tested | Add cases where each operand decides the result on its own |
| `MethodCallRemoval`, `FunctionCallRemoval` (Stryker `MethodExpression`) | The call has no observable effect in tests | Assert the side effect: stored setting, attached listener, message, escaped output |
| `ArrayItemRemoval`, `ArrayItem` | Collection contents are unchecked | Assert membership and length, not only "not empty" |
| `PublicVisibility`, `ProtectedVisibility` | The method is never exercised through its public contract | Call it from outside, or test the behaviour that depends on it |
| `Concat`, `ConcatOperandRemoval` (Stryker `StringLiteral`) | Strings are never asserted exactly | Assert the exact key, event name, role, setting name or message |
| `Coalesce`, `NullSafeMethodCall`, `NullSafePropertyCall` | The null or missing path is untested | Add a test where the value is null or missing |
| `Foreach_`, `UnwrapArrayFilter`, `UnwrapArrayMap`, `UnwrapArrayMerge` | Iteration, filtering or merging results are unchecked | Assert exact results with empty, one-item and mixed input |
| `PregMatchRemoveCaret`, `PregMatchRemoveDollar`, `PregMatchRemoveFlags` (Stryker `Regex`) | Only one matching input is tested | Add inputs that must be accepted and inputs that must be rejected (anchors matter for validation) |
| `Throw_`, `CatchBlockRemoval`, `Catch_`, `Finally_` | Failure handling is unchecked | Assert the exception type and message, and what happens after a caught failure |

For Stryker the same logic applies: `ConditionalExpression` and `BlockStatement` survivors mean a branch is not asserted, `StringLiteral` means an exact string is not checked, `Regex` means a pattern's anchors or alternatives are not exercised.

## Omeka S patterns by tier

Names below are examples to look for, not APIs to assume. Check the signature in the target Omeka S version before writing a test.

### Tier 1: security

- **ACL and permissions** (code that calls `isAllowed`, defines roles, resources and privileges, or checks site or resource ownership). Needs a test per role, including a role that must be **denied** and the owner-versus-other-user case. A survivor that makes a denial branch always true proves nothing tests the unauthorised path.
- **API authorization** (adapters, `api.*.pre` listeners that veto or filter). Assert that the request is rejected or filtered for an unauthorised role, not only that an authorised role succeeds.
- **Site isolation** (queries restricted by site, `Site` and `SitePermission` logic). Assert that a user of site A cannot see or change site B's resources.
- **CSRF and forms.** Assert that invalid or missing tokens, and invalid input, make validation fail with the expected messages.
- **Input validation and output escaping.** Assert hostile and boundary values (empty, too long, wrong type, markup, `javascript:` URLs) and the escaped output, not just a valid sample.
- **Uploads and file access.** Assert the size boundary (exactly the limit passes, one byte over fails), extension and MIME rules, and that paths cannot escape their directory.
- **Query safety.** Assert that user input reaches queries as parameters and that filters cannot be bypassed.
- **Quotas.** Assert inclusive or exclusive limits exactly as documented, and that zero or negative limits mean what the documentation says.

If the correct test fails on the original code, you found a defect. Report it separately (file, input, observed and expected behaviour, proposed fix) and leave production code alone until the user decides. The disposable fixture shows one: its URL helper accepts a protocol-relative `//host` link.

### Tier 2: data integrity

- Persistence: assert what is stored, updated and deleted, including relationships and cascades, by reading it back through the API or repository, not by checking that a call happened.
- Settings and configuration forms: assert the persisted value, defaults and normalisation.
- Install, upgrade and uninstall: assert schema or setting changes, and that running upgrade twice is safe.
- Import and export, JSON-LD and metadata: assert the exact serialised structure for representative and edge records.
- Transactions and storage accounting: assert counts and totals after success **and** after a failure.

### Tier 3: business logic

Boundaries, comparisons, ordering, empty and null input, exceptions with the expected type and message, collection filtering, arithmetic. Use PHPUnit data providers (or `it.each`/`test.each`) for table-like rules, one row per behaviour.

### Tier 4: integration and event wiring

Assert that the right listener is attached to the right identifier and event, with the intended priority, and that the handler changes the outcome. A "was attached" test that only counts calls leaves event names and priorities untested. Verify event names against Omeka S, not from memory. Also assert service factories return the configured class and that `getConfig()` keys the module relies on exist with their documented values.

## Good tests versus change detectors

- **Good:** states a rule ("a file exactly at the limit is accepted, one byte over is rejected") and would still be right after a refactor.
- **Bad:** copies the implementation (re-computing the same expression), asserts private structure, or hard-codes the current output without a rule behind it.
- Prefer existing fixtures and helpers. Do not add mocks of the very thing under test.
- A mutation that is killed only because some unrelated test crashed is not evidence. Check that the failing assertion is the one you wrote.

## Equivalent mutants

A mutant is equivalent when its change cannot alter observable behaviour. In the verified fixtures:

- `if ($role === null) { return false; }` with the `return` removed still returns `false` further down, because `in_array(null, $allowedRoles, true)` is false.
- `page < 1` to `page <= 1` where both paths return `1`.

Before accepting one, explain the reasoning in the report. Prefer listing it as an accepted survivor over adding suppression comments. Comments in source (`@infection-ignore-all`, `// Stryker disable next-line ...`) and mutator `ignore` entries change the project and need the user's explicit approval with a written reason. An unexplained suppression is indistinguishable from gaming the score.

## When to stop

Stop when the agreed scope or time budget is used up, or the remaining survivors are equivalent, need judgement, or need infrastructure that does not exist. Report them. Do not run an open-ended loop until a score is reached.

## Per-survivor record

```text
src/Acl/UploadPolicy.php:20  LessThanOrEqualTo  (Infection, escaped)  tier 1 security
  original : return $sizeBytes <= $maxBytes;
  mutant   : return $sizeBytes <  $maxBytes;
  behaviour: a file exactly at the limit is no longer accepted
  missing  : boundary test at size == limit
  action   : added UploadPolicyDenialTest::testFileExactlyAtTheLimitIsAllowed; re-run by --id; killed
```
