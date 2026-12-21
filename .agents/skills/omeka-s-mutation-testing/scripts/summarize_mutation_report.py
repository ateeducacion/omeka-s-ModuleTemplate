#!/usr/bin/env python3
"""Normalise an Infection or StrykerJS JSON mutation report. Read-only, standard library only (Python 3.8+).

Usage:
    python3 summarize_mutation_report.py REPORT.json [--engine auto|infection|stryker]
                                         [--format text|json] [--top N] [--root DIR]
                                         [--run-started EPOCH] [--partial] [--strict]

Inputs:
    Infection  the file written by `--logger-json` or `logs.json` (keys: stats, escaped, killed, ...)
    StrykerJS  the file written by the `json` reporter (keys: schemaVersion, files, ...)

It maps each engine's statuses onto one vocabulary (killed by tests, killed by static analysis, survived,
not_covered, timeout, error, compile_error, ignored) while keeping the native status, reports each engine's
own scores with their denominators, tiers the survivors for Omeka S (security, data integrity, business
logic, event wiring) and prints harness warnings. It never merges Infection and Stryker numbers into one
percentage.

Three scores are kept apart. The native MSI/score is the engine's own and counts every detected mutant. The
test-kill score is an assertion-only metric: killed by tests / (killed by tests + survived + not covered), so
static-analysis kills, timeouts, runtime errors and syntax errors are neither credit nor penalty. Its covered
variant leaves out the not-covered mutants as well.

Report integrity: pending or unknown statuses, listed mutants that disagree with the engine's own counters,
counters that do not add up, unusable denominators, a report older than --run-started or older than the files
under --root, a Stryker run limited to a line range, and --partial runs (Infection --filter, --id or
--git-diff-*; Stryker --mutate ranges) make the result NOT definitive: scores are then printed as provisional.

Exit codes: 0 report read, 2 unreadable or unrecognised input, 3 with --strict when the result is not definitive.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TIERS = ("security", "data-integrity", "business-logic", "event-wiring")
TIER_LABEL = {
    "security": "1 security control",
    "data-integrity": "2 data integrity",
    "business-logic": "3 business logic",
    "event-wiring": "4 integration and event wiring",
}
# Matched against the original source around the mutant (the statement for Infection, the lines for Stryker).
SECURITY = re.compile(
    r"\bacl\b|isAllowed|getAcl|assertAcl|Permissions|getIdentity|getUser\(|isPermitted|authoriz|authenticat|"
    r"\brole|\bperm|csrf|escape|htmlspecialchars|strip_tags|sanitiz|filter_var|FILTER_|InputFilter|valid|"
    r"upload|mime|extension|quota|isPublic|is_public|visibility|\bowner|password|token|hash_equals|"
    r"setParameter|bindValue|createQueryBuilder|innerHTML|DOMPurify|href|origin|startsWith|javascript:",
    re.I,
)
DATA = re.compile(
    r"persist|flush|\bremove\(|EntityManager|->(update|create|delete|batch\w+)\(|setSetting|getSetting|"
    r"settings\(|transaction|commit|rollback|SchemaTool|\binstall\(|\bupgrade\(|uninstall|JsonLd|"
    r"jsonSerialize|json_encode|json_decode|\bimport|\bexport|file_put_contents|unlink|ALTER TABLE|"
    r"CREATE TABLE|JSON\.(parse|stringify)|localStorage|fetch\(",
    re.I,
)
WIRING = re.compile(
    r"attach\(|attachListeners|getConfig|service_manager|factories|'listeners'|EventManager|->trigger\(|"
    r"\bpriority|\bapi\.[a-z_.]+|\bview\.[a-z_.]+|Factory|addEventListener|\.on\(",
    re.I,
)


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit("error: cannot read %s: %s" % (path, error)) from None
    if not isinstance(data, dict):
        raise SystemExit("error: %s is not a JSON object" % path)
    return data


def detect_engine(data):
    if "stats" in data and "escaped" in data:
        return "infection"
    if "files" in data and "schemaVersion" in data:
        return "stryker"
    raise SystemExit("error: not an Infection (stats/escaped) or StrykerJS (schemaVersion/files) JSON report")


def rel(path, root):
    text = str(path)
    if root:
        base = str(Path(root).resolve())
        if text.startswith(base):
            return text[len(base) :].lstrip("/")
    for marker in ("/app/", "/work/", "/workspace/"):
        if text.startswith(marker):
            return text[len(marker) :]
    return text


FUNCTION = re.compile(
    r"function\s+&?(\w+)|(?:^|\s)(?:async\s+)?(\w+)\s*\([^)]*\)\s*(?:\{|=>)|(\w+)\s*[:=]\s*(?:async\s+)?(?:function|\([^)]*\)\s*=>)"
)


def enclosing_function(source_lines, line):
    """Name of the nearest function or method declared at or above `line` (best effort)."""
    if not line or not source_lines:
        return ""
    for index in range(min(line, len(source_lines)) - 1, -1, -1):
        match = FUNCTION.search(source_lines[index])
        if match and (match.group(1) or match.group(2) or match.group(3)) not in (
            "if",
            "for",
            "while",
            "switch",
            "catch",
            "return",
        ):
            return match.group(1) or match.group(2) or match.group(3)
    return ""


def changed_lines(diff):
    return "\n".join(row[1:] for row in diff.splitlines() if row[:1] in "+-" and row[:3] not in ("+++", "---"))


def tier_for(path, text):
    if SECURITY.search(text):
        return "security"
    if DATA.search(text):
        return "data-integrity"
    if WIRING.search(text):
        return "event-wiring"
    return "business-logic"


def pct(numerator, denominator):
    """Percentage rounded half up to two decimals, like Infection (PHP_ROUND_HALF_UP) and Stryker's reports."""
    if not denominator:
        return None
    return float((Decimal(100) * numerator / Decimal(denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# (report key, status, native label, stats key holding the engine's own count)
INFECTION_GROUPS = (
    ("killed", "killed", "killed by tests", "killedCount"),
    ("killedByStaticAnalysis", "killed_static", "killed by static analysis", "killedByStaticAnalysisCount"),
    ("escaped", "survived", "escaped", "escapedCount"),
    ("uncovered", "not_covered", "not covered", "notCoveredCount"),
    ("timeouted", "timeout", "timed out", "timeOutCount"),
    ("errored", "error", "errored", "errorCount"),
    ("syntaxErrors", "compile_error", "syntax error", "syntaxErrorCount"),
    ("ignored", "ignored", "ignored", "ignoredCount"),
)
INFECTION_STATS = ("totalMutantsCount", "msi", "coveredCodeMsi", "mutationCodeCoverage") + tuple(
    g[3] for g in INFECTION_GROUPS
)


def read_infection(data, root):
    stats = data.get("stats") or {}
    mutants, problems = [], []
    for group, status, native, count_key in INFECTION_GROUPS:
        if not isinstance(data.get(group), list):
            problems.append(("incomplete", "the report has no '%s' list" % group))
        listed = data.get(group) if isinstance(data.get(group), list) else []
        if isinstance(stats.get(count_key), int) and stats[count_key] != len(listed):
            problems.append(
                (
                    "inconsistent",
                    "'%s' lists %d mutants but stats.%s says %d" % (group, len(listed), count_key, stats[count_key]),
                )
            )
        for item in listed:
            mutator = item.get("mutator") or {}
            path = rel(mutator.get("originalFilePath", "?"), root)
            original = mutator.get("originalSourceCode", "") or ""
            diff = item.get("diff", "") or ""
            function = enclosing_function(original.splitlines(), mutator.get("originalStartLine"))
            context = "\n".join([path, function, changed_lines(diff)])
            mutants.append(
                {
                    "id": item.get("id"),
                    "status": status,
                    "native_status": native,
                    "file": path,
                    "line": mutator.get("originalStartLine"),
                    "mutator": mutator.get("mutatorName"),
                    "function": function,
                    "diff": diff.strip(),
                    "tier": tier_for(path, context),
                }
            )
    missing = [key for key in INFECTION_STATS if not isinstance(stats.get(key), (int, float))]
    if missing:
        problems.append(("incomplete", "stats lacks numeric %s" % ", ".join(missing)))
    num = lambda key: stats.get(key) if isinstance(stats.get(key), (int, float)) else 0  # noqa: E731
    killed_tests, killed_sa = num("killedCount"), num("killedByStaticAnalysisCount")
    errors, syntax = num("errorCount"), num("syntaxErrorCount")
    timeouts, not_covered, survived = num("timeOutCount"), num("notCoveredCount"), num("escapedCount")
    skipped, ignored, total = num("skippedCount"), num("ignoredCount"), num("totalMutantsCount")
    parts = killed_tests + killed_sa + errors + syntax + timeouts + not_covered + survived + ignored + skipped
    if not missing and parts != total:
        problems.append(
            (
                "inconsistent",
                "the status counters add up to %d but totalMutantsCount is %d" % (parts, total),
            )
        )
    tested = total - skipped - ignored
    detected = killed_tests + killed_sa + errors + syntax + timeouts
    covered_denominator = tested - not_covered
    if tested <= 0 and not missing:
        problems.append(
            ("invalid", "no tested mutants (total - skipped - ignored = %d): no score can be computed" % tested)
        )
    elif covered_denominator <= 0 and tested > 0:
        problems.append(("invalid", "every tested mutant is not covered: the covered-code score has no denominator"))
    verdicts = killed_tests + survived + not_covered
    scores = {
        "native_msi": stats.get("msi"),
        "native_covered_msi": stats.get("coveredCodeMsi"),
        "native_mutation_code_coverage": stats.get("mutationCodeCoverage"),
        "recomputed_msi": pct(detected, tested),
        "recomputed_covered_msi": pct(detected, covered_denominator),
        "msi_formula": "(killed by tests + killed by static analysis + errors + syntax errors + timeouts) / (total - skipped - ignored)",
        "covered_msi_formula": "same numerator / (total - skipped - ignored - not covered)",
        "msi_denominator": tested,
        "covered_msi_denominator": covered_denominator,
        "test_kill_score": pct(killed_tests, verdicts),
        "covered_test_kill_score": pct(killed_tests, killed_tests + survived),
        "test_kill_formula": "killed by tests / (killed by tests + survived + not covered)",
        "covered_test_kill_formula": "killed by tests / (killed by tests + survived)",
        "test_kill_denominator": verdicts,
        "covered_test_kill_denominator": killed_tests + survived,
        "errors_and_timeouts": "errors, syntax errors, static-analysis kills and timeouts count as detected in the native MSI "
        "(--with-timeouts / timeoutsAsEscaped changes timeouts); the test-kill score ignores them",
    }
    counts = {
        "total": total,
        "killed": killed_tests,
        "killed_by_static_analysis": killed_sa,
        "survived": survived,
        "not_covered": not_covered,
        "timeout": timeouts,
        "error": errors,
        "compile_error": syntax,
        "ignored": ignored,
        "skipped": skipped,
        "pending": 0,
        "unknown": 0,
    }
    return {
        "engine": "infection",
        "engine_version": None,
        "counts": counts,
        "scores": scores,
        "mutants": mutants,
        "problems": problems,
    }


STRYKER_STATUS = {
    "Killed": "killed",
    "Survived": "survived",
    "NoCoverage": "not_covered",
    "Timeout": "timeout",
    "RuntimeError": "error",
    "CompileError": "compile_error",
    "Ignored": "ignored",
    "Pending": "pending",
}


def stryker_span(source_lines, location):
    """Exact original text of the mutated span (Stryker positions are 1-based; the end column is exclusive)."""
    start, end = location.get("start") or {}, location.get("end") or {}
    try:
        l1, c1, l2, c2 = start["line"], start["column"], end["line"], end["column"]
    except KeyError:
        return None
    if not (1 <= l1 <= l2 <= len(source_lines)):
        return None
    if l1 == l2:
        return source_lines[l1 - 1][c1 - 1 : c2 - 1]
    first, last = source_lines[l1 - 1][c1 - 1 :], source_lines[l2 - 1][: c2 - 1]
    return "\n".join([first] + source_lines[l1 : l2 - 1] + [last])


def read_stryker(data, root):
    mutants, problems = [], []
    seen = Counter()
    for file_name, entry in (data.get("files") or {}).items():
        source_lines = (entry.get("source") or "").splitlines()
        for item in entry.get("mutants") or []:
            location = item.get("location") or {}
            start = location.get("start") or {}
            end = location.get("end") or start
            line, end_line = start.get("line"), end.get("line")
            snippet = ""
            if line and source_lines:
                snippet = "\n".join(source_lines[line - 1 : (end_line or line)])
            span = stryker_span(source_lines, location)
            replacement = item.get("replacement") or ""
            context = "\n".join([file_name, enclosing_function(source_lines, line), snippet, replacement])
            native = item.get("status")
            if native is None:
                problems.append(("incomplete", "mutant %s in %s has no status" % (item.get("id"), file_name)))
                native = "?"
            seen[(file_name, str(item.get("id")))] += 1
            if span is not None:
                diff = "- %s\n+ %s" % (span.strip(), replacement.strip())
                diff_kind = "exact mutated span replaced by the mutant"
            else:
                diff = "- %s\n+ %s" % (snippet.strip(), replacement.strip())
                diff_kind = "source excerpt (line(s) of the mutant) and replacement; not an exact diff"
            mutants.append(
                {
                    "id": str(item.get("id")),
                    "status": STRYKER_STATUS.get(native, "unknown"),
                    "native_status": native,
                    "file": rel(file_name, root),
                    "line": line,
                    "mutator": item.get("mutatorName"),
                    "function": enclosing_function(source_lines, line),
                    "diff": diff,
                    "diff_kind": diff_kind,
                    "tier": tier_for(file_name, context),
                }
            )
    c = Counter(m["status"] for m in mutants)
    unknown = sorted({m["native_status"] for m in mutants if m["status"] == "unknown"})
    if unknown:
        problems.append(("incomplete", "unknown mutant status(es) %s: scores exclude them" % ", ".join(unknown)))
    if c["pending"]:
        problems.append(
            (
                "incomplete",
                "%d mutants are still Pending: the run did not finish (interrupted or failed)" % c["pending"],
            )
        )
    duplicated = [key for key, n in seen.items() if n > 1]
    if duplicated:
        problems.append(("inconsistent", "%d mutant id(s) appear more than once in the same file" % len(duplicated)))
    major = str(data.get("schemaVersion", "")).split(".")[0]
    if major != "1":
        problems.append(("incomplete", "schemaVersion %r was not verified (1.x was)" % data.get("schemaVersion")))
    config = data.get("config") or {}
    ranged = [m for m in (config.get("mutate") or []) if isinstance(m, str) and re.search(r":\d+(-\d+)?(:\d+)?$", m)]
    if ranged:
        problems.append(
            ("partial", "the run was limited to a line range (%s): this is not a project score" % ", ".join(ranged))
        )
    if config.get("dryRunOnly"):
        problems.append(("incomplete", "this was a dry run: no mutants were tested"))
    detected = c["killed"] + c["timeout"]
    valid = detected + c["survived"] + c["not_covered"]
    covered = detected + c["survived"]
    if mutants and valid <= 0:
        problems.append(("invalid", "no valid mutants (every mutant errored or was ignored): no score can be computed"))
    elif mutants and covered <= 0:
        problems.append(("invalid", "every valid mutant is not covered: the covered-code score has no denominator"))
    verdicts = c["killed"] + c["survived"] + c["not_covered"]
    scores = {
        "native_msi": None,
        "native_covered_msi": None,
        "recomputed_msi": pct(detected, valid),
        "recomputed_covered_msi": pct(detected, covered),
        "msi_formula": "(killed + timeout) / (killed + timeout + survived + no coverage)",
        "covered_msi_formula": "(killed + timeout) / (killed + timeout + survived)",
        "msi_denominator": valid,
        "covered_msi_denominator": covered,
        "test_kill_score": pct(c["killed"], verdicts),
        "covered_test_kill_score": pct(c["killed"], c["killed"] + c["survived"]),
        "test_kill_formula": "killed / (killed + survived + no coverage)",
        "covered_test_kill_formula": "killed / (killed + survived)",
        "test_kill_denominator": verdicts,
        "covered_test_kill_denominator": c["killed"] + c["survived"],
        "errors_and_timeouts": "timeouts counted as detected; runtime and compile errors excluded from the score (Stryker); "
        "the test-kill score ignores timeouts, errors and compile errors",
        "note": "the JSON report stores no score: computed here from the statuses with Stryker's documented definitions",
    }
    counts = {
        "total": len(mutants),
        "killed": c["killed"],
        "killed_by_static_analysis": 0,
        "survived": c["survived"],
        "not_covered": c["not_covered"],
        "timeout": c["timeout"],
        "error": c["error"],
        "compile_error": c["compile_error"],
        "ignored": c["ignored"],
        "skipped": 0,
        "pending": c["pending"],
        "unknown": c["unknown"],
    }
    framework = data.get("framework") or {}
    return {
        "engine": "stryker",
        "engine_version": framework.get("version"),
        "counts": counts,
        "scores": scores,
        "mutants": mutants,
        "problems": problems,
        "incremental": bool(config.get("incremental")),
    }


def newest_project_file(root):
    """(mtime, relative path) of the most recently modified source or test file under root (best effort)."""
    skip = {
        "vendor",
        "node_modules",
        ".git",
        ".infection",
        "build",
        "reports",
        ".stryker-tmp",
        "dist",
        ".phpunit.cache",
    }
    newest = (0.0, "")
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            if name.endswith(
                (".php", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".phtml", ".json", ".json5", ".xml")
            ):
                path = os.path.join(folder, name)
                try:
                    mtime = os.path.getmtime(path)
                except OSError:
                    continue
                if mtime > newest[0]:
                    newest = (mtime, os.path.relpath(path, root))
    return newest


STALE_SLACK = 2.0  # seconds


def apply_freshness(result, report_path, root, run_started, partial):
    problems = result["problems"]
    try:
        report_time = os.path.getmtime(report_path)
    except OSError:
        report_time = None
    if run_started is not None and report_time is not None and report_time + STALE_SLACK < run_started:
        problems.append(
            (
                "stale",
                "the report is older than the run you started (--run-started): that run failed or was interrupted "
                "and this file is left over from an earlier one",
            )
        )
    if root and report_time is not None:
        mtime, name = newest_project_file(root)
        if mtime > report_time + STALE_SLACK:
            problems.append(
                (
                    "stale",
                    "%s changed after the report was written: re-run before trusting these numbers" % name,
                )
            )
    if partial:
        problems.append(
            (
                "partial",
                "--partial: the run was limited (Infection --filter, --id or --git-diff-*; Stryker --mutate range); "
                "not a project score",
            )
        )


def warnings_for(result):
    counts, scores, found = result["counts"], result["scores"], []
    detected = counts["killed"] + counts["killed_by_static_analysis"] + counts["timeout"]
    if counts["total"] == 0:
        found.append(
            "ZERO mutants were generated: this is a setup failure, not a pass (wrong source scope, filter, or coverage)."
        )
    if counts["total"] and counts["killed"] == 0:
        extra = (
            " Static analysis killed %d, which is not evidence about the tests." % counts["killed_by_static_analysis"]
            if counts["killed_by_static_analysis"]
            else ""
        )
        found.append(
            "No mutant was killed by a failing test: suspect the harness (wrong coverage path, tests not run, mutant not applied) before blaming the tests."
            + extra
        )
    elif counts["killed_by_static_analysis"] and counts["killed_by_static_analysis"] >= counts["killed"]:
        found.append(
            "Static analysis killed %d mutants against %d killed by tests: the MSI is mostly static-analysis credit; "
            "read the test-kill score for test strength." % (counts["killed_by_static_analysis"], counts["killed"])
        )
    if detected and counts["timeout"] / float(detected) >= 0.3:
        found.append(
            "Timeouts are %d of %d detected mutants: a score built on timeouts is a false pass. Re-run with fewer workers and compare."
            % (counts["timeout"], detected)
        )
    error_total = counts["error"] + counts["compile_error"]
    if counts["total"] and error_total / float(counts["total"]) >= 0.2:
        found.append(
            "%d of %d mutants errored: investigate the infrastructure (not the tests)." % (error_total, counts["total"])
        )
    if result["engine"] == "infection":
        if counts["total"] and counts["not_covered"] == 0:
            found.append(
                "No not-covered mutants are listed. Either every mutant is covered, or Infection ran without --with-uncovered and omitted mutants on lines no test executes (the report cannot tell which), so the MSI can be optimistic. Compare runs only when both used --with-uncovered."
            )
        native, recomputed = scores["native_msi"], scores["recomputed_msi"]
        if native is not None and recomputed is not None and abs(native - recomputed) > 0.05:
            found.append(
                "Reported MSI %.2f differs from the recomputed %.2f: timeouts may be configured as escaped."
                % (native, recomputed)
            )
    if result.get("incremental"):
        found.append(
            "Stryker incremental mode was on: some results were reused from an earlier run. Config, dependency and environment changes are not detected; use --force for a number you quote."
        )
    return found


def render_text(result, top):
    counts, scores = result["counts"], result["scores"]
    prov = "" if result["definitive"] else " (PROVISIONAL)"
    lines = ["engine: %s%s" % (result["engine"], " " + result["engine_version"] if result["engine_version"] else "")]
    if not result["definitive"]:
        lines.append("RESULT NOT DEFINITIVE: do not quote the scores below as a mutation score.")
        for problem in result["problems"]:
            lines.append("  [%s] %s" % (problem["kind"], problem["text"]))
    lines.append(
        "mutants: %d total | killed by tests %d | killed by static analysis %d | survived %d | not covered %d | timeout %d | error %d | compile error %d | ignored %d | pending %d | unknown %d"
        % (
            counts["total"],
            counts["killed"],
            counts["killed_by_static_analysis"],
            counts["survived"],
            counts["not_covered"],
            counts["timeout"],
            counts["error"],
            counts["compile_error"],
            counts["ignored"],
            counts["pending"],
            counts["unknown"],
        )
    )
    msi = scores["native_msi"] if scores["native_msi"] is not None else scores["recomputed_msi"]
    cov = scores["native_covered_msi"] if scores["native_covered_msi"] is not None else scores["recomputed_covered_msi"]
    lines.append("mutation score%s: %s%% (denominator %s)" % (prov, msi, scores["msi_denominator"]))
    lines.append("covered-code score%s: %s%% (denominator %s)" % (prov, cov, scores["covered_msi_denominator"]))
    lines.append(
        "test-kill score%s: %s%% (%s; denominator %s)"
        % (prov, scores["test_kill_score"], scores["test_kill_formula"], scores["test_kill_denominator"])
    )
    lines.append(
        "covered test-kill score%s: %s%% (%s; denominator %s)"
        % (
            prov,
            scores["covered_test_kill_score"],
            scores["covered_test_kill_formula"],
            scores["covered_test_kill_denominator"],
        )
    )
    lines.append("scoring: " + scores["errors_and_timeouts"])
    for warning in result["warnings"]:
        lines.append("WARNING: " + warning)
    survivors = [m for m in result["mutants"] if m["status"] in ("survived", "not_covered")]
    by_tier = {tier: [m for m in survivors if m["tier"] == tier] for tier in TIERS}
    lines.append("")
    lines.append(
        "survivors by tier (survived + not covered; tiers are a regex heuristic over file path, enclosing function and changed lines: check each one):"
    )
    for tier in TIERS:
        group = by_tier[tier]
        lines.append("  tier %s: %d" % (TIER_LABEL[tier], len(group)))
        for mutant in group[:top]:
            lines.append(
                "    %s:%s  %s  [%s]  id=%s"
                % (mutant["file"], mutant["line"], mutant["mutator"], mutant["native_status"], mutant["id"])
            )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("report")
    parser.add_argument("--engine", choices=("auto", "infection", "stryker"), default="auto")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--top", type=int, default=15, help="survivors listed per tier in text output")
    parser.add_argument("--root", help="project root, used to shorten file paths and to detect a stale report")
    parser.add_argument(
        "--run-started",
        type=float,
        help="epoch seconds taken just before the mutation command (date +%%s); an older report is a leftover",
    )
    parser.add_argument("--partial", action="store_true", help="the run was limited (filter, id, git diff, line range)")
    parser.add_argument("--strict", action="store_true", help="exit 3 when the result is not definitive")
    args = parser.parse_args(argv)
    data = load(args.report)
    engine = detect_engine(data) if args.engine == "auto" else args.engine
    result = read_infection(data, args.root) if engine == "infection" else read_stryker(data, args.root)
    apply_freshness(result, args.report, args.root, args.run_started, args.partial)
    result["problems"] = [{"kind": kind, "text": text} for kind, text in result["problems"]]
    result["definitive"] = not result["problems"]
    result["warnings"] = warnings_for(result)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result, args.top))
    return 3 if args.strict and not result["definitive"] else 0


if __name__ == "__main__":
    sys.exit(main())
