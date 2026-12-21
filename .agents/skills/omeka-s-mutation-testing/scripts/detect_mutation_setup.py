#!/usr/bin/env python3
"""Detect how an Omeka S module or theme can be mutation tested. Read-only, standard library only (Python 3.8+).

Usage:
    python3 detect_mutation_setup.py [PROJECT_DIR] [--json]

Prints a short human summary followed by the JSON report; with --json, only the JSON report.
It never installs anything, never writes files and never runs the project's tests. The only
commands it runs are `php -v` and `php -m` (to list coverage drivers) and `git status --porcelain`.
It also reports which mutation tools are installed LOCALLY (vendor/bin, node_modules/.bin) and the
command that runs them without any chance of a silent download; a tool that is not installed locally is
reported as missing, never as something to fetch on the fly.

The report describes the project; it does not decide for you. Read the `blockers` and `notes`
lists first. Exit codes: 0 report produced, 2 the directory does not exist.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_READ = 400_000
TEST_RUNNERS = ("vitest", "jest", "mocha")
LOCKFILES = (
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("bun.lockb", "bun"),
    ("bun.lock", "bun"),
    ("package-lock.json", "npm"),
    ("npm-shrinkwrap.json", "npm"),
)
SKIP_DIRS = {".git", "vendor", "node_modules", ".stryker-tmp", ".infection", "reports", "dist", "build"}


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:MAX_READ]
    except OSError:
        return ""


def read_json(path):
    try:
        return json.loads(read_text(path))
    except ValueError:
        return None


def read_json5_like(path):
    """Best-effort read of a JSON5 file: strips // and /* */ comments and trailing commas."""
    text = read_text(path)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(^|[^:\"'])//[^\n]*", r"\1", text)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    try:
        return json.loads(text)
    except ValueError:
        return None


def read_ini(path):
    values = {}
    for line in read_text(path).splitlines():
        match = re.match(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*\"?([^\"\n]*)\"?\s*$", line)
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def first_existing(root, names):
    for name in names:
        if (root / name).is_file():
            return name
    return None


def run(argv, cwd=None):
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def detect_omeka(root):
    info = {"kind": "unknown", "name": None, "version": None, "omeka_version_constraint": None, "module_php": False}
    module_ini, theme_ini = root / "config" / "module.ini", root / "config" / "theme.ini"
    if module_ini.is_file():
        ini = read_ini(module_ini)
        info.update(kind="module", name=ini.get("name"), version=ini.get("version"))
        info["omeka_version_constraint"] = ini.get("omeka_version_constraint")
    elif theme_ini.is_file():
        ini = read_ini(theme_ini)
        info.update(kind="theme", name=ini.get("name"), version=ini.get("version"))
        info["omeka_version_constraint"] = ini.get("omeka_version_constraint")
    info["module_php"] = (root / "Module.php").is_file()
    return info


def installed_version(root, package):
    lock = read_json(root / "composer.lock")
    if isinstance(lock, dict):
        for section in ("packages", "packages-dev"):
            for item in lock.get(section, []):
                if item.get("name") == package:
                    return item.get("version")
    return None


def pest_style_files(root, test_dirs):
    """Count test files written in Pest style (it()/test() closures) versus PHPUnit classes."""
    pest, phpunit = 0, 0
    for directory in test_dirs:
        for path in Path(root, directory).rglob("*.php"):
            if any(part in SKIP_DIRS or part == "stubs" for part in path.relative_to(root).parts):
                continue
            text = read_text(path)
            if re.search(r"^\s*(it|test)\(", text, re.M):
                pest += 1
            elif re.search(r"extends\s+\\?[\w\\]*TestCase", text):
                phpunit += 1
    return pest, phpunit


def classify_php_tests(root, test_dirs):
    """Return (level, evidence). Level is stubbed, core-integrated, mixed or unknown."""
    integration, stubbed, evidence = False, False, []
    markers = (
        (r"Omeka\\Test\\(DbTestCase|AbstractHttpControllerTestCase)", "extends an Omeka core test case"),
        (r"database\.ini", "refers to database.ini"),
        (r"application/test|application/src/Test", "refers to the core test tree"),
    )
    stub_dirs = [d for d in ("test/stubs", "tests/stubs", "test/Support", "tests/Support") if (root / d).is_dir()]
    if stub_dirs:
        stubbed = True
        evidence.append("stub directory: %s" % ", ".join(stub_dirs))
    for directory in test_dirs:
        for path in Path(root, directory).rglob("*.php"):
            if any(part in SKIP_DIRS or part == "stubs" for part in path.relative_to(root).parts):
                continue
            text = read_text(path)
            for pattern, why in markers:
                if re.search(pattern, text):
                    integration = True
                    evidence.append("%s: %s" % (path.relative_to(root).as_posix(), why))
                    break
    if integration and stubbed:
        return "mixed", evidence[:6]
    if integration:
        return "core-integrated", evidence[:6]
    if stubbed:
        return "stubbed", evidence[:6]
    return "unknown", evidence


def detect_php(root):
    php = {
        "composer_json": (root / "composer.json").is_file(),
        "composer_lock": (root / "composer.lock").is_file(),
        "php_constraint": None,
        "platform_php": None,
        "phpunit_config": first_existing(
            root, ("test/phpunit.xml", "test/phpunit.xml.dist", "tests/phpunit.xml", "phpunit.xml", "phpunit.xml.dist")
        ),
        "phpunit_version": installed_version(root, "phpunit/phpunit"),
        "infection_installed": False,
        "infection_version": installed_version(root, "infection/infection"),
        "infection_config": first_existing(
            root, ("infection.json5", "infection.json", "infection.json.dist", "infection.json5.dist")
        ),
        "infection_plugin_allowed": None,
        "source_candidates": [],
        "test_directories": [],
        "test_level": "unknown",
        "test_level_evidence": [],
        "mocking_libraries": [],
        "vendor_bin_infection": (root / "vendor" / "bin" / "infection").exists(),
        "pest_declared": False,
        "pest_version": installed_version(root, "pestphp/pest"),
        "pest_mutation_capable": None,
        "pest_test_files": 0,
        "phpunit_class_test_files": 0,
        "pest_scoping_calls": 0,
        "vendor_bin_pest": (root / "vendor" / "bin" / "pest").exists(),
        "composer_mutation_scripts": [],
    }
    composer = read_json(root / "composer.json") or {}
    config = composer.get("config") or {}
    php["php_constraint"] = (composer.get("require") or {}).get("php")
    php["platform_php"] = (config.get("platform") or {}).get("php")
    allowed = config.get("allow-plugins")
    if isinstance(allowed, dict):
        php["infection_plugin_allowed"] = bool(allowed.get("infection/extension-installer"))
    elif allowed is True:
        php["infection_plugin_allowed"] = True
    dev = composer.get("require-dev") or {}
    php["infection_installed"] = "infection/infection" in dev or php["vendor_bin_infection"]
    php["pest_declared"] = "pestphp/pest" in dev or "pestphp/pest" in (composer.get("require") or {})
    for name, command in (composer.get("scripts") or {}).items():
        text = " ".join(command) if isinstance(command, list) else str(command)
        if re.search(r"--mutate|infection", text):
            php["composer_mutation_scripts"].append(name)
    for lib in ("brain/monkey", "mockery/mockery", "antecedent/patchwork", "phpspec/prophecy"):
        if lib in dev or lib in (composer.get("require") or {}):
            php["mocking_libraries"].append(lib)
    for name in ("src", "Module.php", "config/module.config.php"):
        if (root / name).exists():
            php["source_candidates"].append(name)
    seen = set()
    for name in ("test", "tests", "Test", "Tests"):
        if (root / name).is_dir() and name.lower() not in seen:  # case-insensitive file systems list one folder twice
            seen.add(name.lower())
            php["test_directories"].append(name)
    if php["test_directories"]:
        php["test_level"], php["test_level_evidence"] = classify_php_tests(root, php["test_directories"])
        php["pest_test_files"], php["phpunit_class_test_files"] = pest_style_files(root, php["test_directories"])
        for directory in php["test_directories"]:
            for path in Path(root, directory).rglob("*.php"):
                if not any(part in SKIP_DIRS or part == "stubs" for part in path.relative_to(root).parts):
                    php["pest_scoping_calls"] += len(re.findall(r"\b(?:covers|mutates)\(", read_text(path)))
    # Pest mutation testing exists from Pest 3 (documented; reproduced with 3.8.7). Older Pest is "not capable".
    version = php["pest_version"] or ""
    major = re.search(r"(\d+)", version)
    if php["pest_declared"] or php["vendor_bin_pest"]:
        php["pest_mutation_capable"] = (int(major.group(1)) >= 3) if major else None
    php["engine"] = choose_php_engine(php)
    return php


def choose_php_engine(php):
    """Infection is the default. Pest only when the project already runs a mutation-capable Pest. Never both."""
    has_pest = php["pest_declared"] or php["vendor_bin_pest"]
    has_infection = php["infection_installed"] or bool(php["infection_config"])
    if has_infection:
        reason = "Infection is already installed or configured: keep it"
        if has_pest:
            reason += "; Pest is also present, but two PHP engines must never be mixed in one comparison"
        return {"recommended": "infection", "reason": reason}
    if has_pest and php["pest_mutation_capable"]:
        return {
            "recommended": "pest",
            "reason": "the project already uses Pest %s (mutation testing is built in) and has no Infection setup"
            % (php["pest_version"] or "3+"),
        }
    if has_pest:
        return {
            "recommended": "infection",
            "reason": "Pest %s has no mutation testing (it arrived in Pest 3); do not upgrade Pest or convert tests for this"
            % (php["pest_version"] or "(version unknown)"),
        }
    return {"recommended": "infection", "reason": "PHPUnit project: Infection is the default engine"}


def detect_js(root):
    js = {
        "package_json": (root / "package.json").is_file(),
        "package_manager": None,
        "lockfile": None,
        "module_type": None,
        "test_runner": "none",
        "runner_evidence": [],
        "installed_versions": {},
        "stryker_installed": False,
        "stryker_config": first_existing(
            root,
            (
                "stryker.config.json",
                "stryker.config.mjs",
                "stryker.config.js",
                "stryker.config.cjs",
                ".stryker.conf.json",
                ".stryker.conf.js",
            ),
        ),
        "stryker_packages": [],
        "stryker_local_bin": (root / "node_modules" / ".bin" / "stryker").exists(),
        "stryker_command": None,
        "dependencies_installed": (root / "node_modules").is_dir() or (root / ".pnp.cjs").is_file(),
        "typescript": (root / "tsconfig.json").is_file(),
        "test_script": None,
        "node_engine": None,
        "source_candidates": [],
    }
    package = read_json(root / "package.json") or {}
    for name, manager in LOCKFILES:
        if (root / name).is_file():
            js["lockfile"], js["package_manager"] = name, manager
            break
    if js["package_manager"] is None and package.get("packageManager"):
        js["package_manager"] = str(package["packageManager"]).split("@")[0]
    js["module_type"] = package.get("type") or "commonjs"
    scripts = package.get("scripts") or {}
    js["test_script"] = scripts.get("test")
    js["node_engine"] = (package.get("engines") or {}).get("node")
    deps = {}
    deps.update(package.get("dependencies") or {})
    deps.update(package.get("devDependencies") or {})
    found = [r for r in TEST_RUNNERS if r in deps]
    for name in found:
        js["runner_evidence"].append("%s in package.json (%s)" % (name, deps[name]))
    for config_name, runner in (
        ("vitest.config.js", "vitest"),
        ("vitest.config.ts", "vitest"),
        ("vitest.config.mjs", "vitest"),
        ("jest.config.js", "jest"),
        ("jest.config.ts", "jest"),
        ("jest.config.cjs", "jest"),
        ("jest.config.mjs", "jest"),
        (".mocharc.json", "mocha"),
        (".mocharc.js", "mocha"),
        (".mocharc.cjs", "mocha"),
        (".mocharc.yml", "mocha"),
    ):
        if (root / config_name).is_file():
            js["runner_evidence"].append("config file %s" % config_name)
            if runner not in found:
                found.append(runner)
    if "jest" in package and "jest" not in found:
        found.append("jest")
    if found:
        js["test_runner"] = found[0] if len(found) == 1 else "multiple: " + ", ".join(found)
    for package_name in ("vitest", "jest", "mocha", "@stryker-mutator/core", "@stryker-mutator/mocha-runner"):
        installed = read_json(root / "node_modules" / package_name / "package.json")
        if isinstance(installed, dict) and installed.get("version"):
            js["installed_versions"][package_name] = installed["version"]
    js["stryker_packages"] = sorted(k for k in deps if k.startswith("@stryker-mutator/"))
    js["stryker_installed"] = "@stryker-mutator/core" in deps
    for name in ("src", "lib", "asset/js", "asset/src", "assets/js", "js"):
        if (root / name).is_dir():
            js["source_candidates"].append(name)
    js["stryker_command"] = local_stryker_command(js, root)
    return js


# Commands that run an INSTALLED binary and cannot fetch one: npx --no-install and bunx --no-install were run
# against a project without Stryker and refused; `pnpm exec` and `yarn run` are documented to resolve only the
# project's own dependencies (pnpm dlx and yarn dlx are the downloaders and are never used).
LOCAL_RUNNERS = {
    "npm": "npx --no-install stryker",
    "pnpm": "pnpm exec stryker",
    "yarn": "yarn run stryker",
    "bun": "bun run stryker",
}


def local_stryker_command(js, root):
    """The command prefix to run Stryker, or None when it is not installed locally (never a downloading form)."""
    if not (js["stryker_local_bin"] or ((root / ".pnp.cjs").is_file() and js["stryker_installed"])):
        return None
    manager = js["package_manager"]
    if manager in LOCAL_RUNNERS:
        return LOCAL_RUNNERS[manager]
    return "node_modules/.bin/stryker" if js["stryker_local_bin"] else None


def detect_environment(root):
    env = {
        "makefile_targets": [],
        "docker_compose_files": [],
        "compose_services": [],
        "workflows": [],
        "dockerfiles": [],
    }
    makefile = read_text(root / "Makefile")
    for match in re.finditer(r"^([A-Za-z0-9_.-]+):(?!=)", makefile, re.M):
        name = match.group(1)
        if re.search(r"test|mutat|coverage|infection|stryker|phpunit|lint", name):
            env["makefile_targets"].append(name)
    for name in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"):
        if (root / name).is_file():
            env["docker_compose_files"].append(name)
            in_services = False
            for line in read_text(root / name).splitlines():
                if re.match(r"^services:\s*$", line):
                    in_services = True
                    continue
                if in_services:
                    if re.match(r"^\S", line):
                        in_services = False
                        continue
                    match = re.match(r"^  ([A-Za-z0-9_.-]+):\s*$", line)
                    if match:
                        env["compose_services"].append(match.group(1))
    env["dockerfiles"] = sorted(p.name for p in root.glob("Dockerfile*") if p.is_file())
    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        for path in sorted(workflows.glob("*.y*ml")):
            text = read_text(path)
            tags = [
                word
                for word in ("phpunit", "infection", "stryker", "pcov", "xdebug", "vitest", "jest")
                if word in text.lower()
            ]
            env["workflows"].append({"file": path.name, "mentions": tags})
    return env


def detect_coverage_reports(root):
    found = []
    for name in (
        "coverage.xml",
        "clover.xml",
        "build/coverage",
        "coverage",
        "build/logs/clover.xml",
        ".infection",
        "reports/mutation",
        "reports/stryker-incremental.json",
    ):
        if (root / name).exists():
            found.append(name)
    return found


def local_php():
    out = run(["php", "-v"])
    if not out:
        return None
    version = re.search(r"PHP (\d+\.\d+\.\d+)", out)
    modules = run(["php", "-m"]) or ""
    drivers = [name for name in ("pcov", "xdebug") if re.search(r"^%s$" % name, modules, re.M | re.I)]
    return {"version": version.group(1) if version else None, "coverage_drivers": drivers}


def git_state(root):
    out = run(["git", "status", "--porcelain"], cwd=str(root))
    if out is None:
        return {"is_repo": False, "dirty_files": []}
    return {"is_repo": True, "dirty_files": [line[3:] for line in out.splitlines()][:20]}


def php_ge(version, minimum):
    def parts(value):
        return tuple(int(x) for x in re.findall(r"\d+", value)[:3])

    return bool(version) and parts(version) >= parts(minimum)


def judge(report):
    """Blockers (stop) and notes (decide) derived from the facts above. Facts first, advice second."""
    blockers, notes = [], []
    php, js, omeka = report["php"], report["js"], report["omeka"]
    has_php_tests = bool(php["phpunit_config"] or php["test_directories"])
    has_js_tests = js["test_runner"] != "none"
    if omeka["kind"] == "unknown":
        notes.append("No config/module.ini or config/theme.ini here: confirm this is the module or theme root.")
    if not has_php_tests and not has_js_tests:
        blockers.append(
            "No PHPUnit or JavaScript test setup found: there is nothing to mutation test. Write tests first."
        )
    if has_php_tests:
        local = report["local_php"]
        if php["test_level"] in ("core-integrated", "mixed"):
            notes.append(
                "PHP tests touch the Omeka S core test tree or database: use a disposable instance and a narrow scope, do not run workers in parallel against one database."
            )
        if local and not local["coverage_drivers"]:
            notes.append(
                "The local PHP has no pcov or xdebug. If the tests run in a container, check the driver there; otherwise install one (Infection needs line coverage)."
            )
        if php["platform_php"] and not php_ge(php["platform_php"], "8.1"):
            notes.append(
                "composer.json config.platform.php is %s: Infection cannot be resolved against it (current releases need PHP 8.1 to 8.3 or newer). Do not edit it without asking."
                % php["platform_php"]
            )
        if php["infection_installed"] and php["infection_plugin_allowed"] is False:
            notes.append("config.allow-plugins disables infection/extension-installer.")
        engine = php["engine"]
        notes.append("PHP engine: %s (%s)." % (engine["recommended"], engine["reason"]))
        if engine["recommended"] == "infection" and not php["infection_installed"]:
            notes.append(
                "Infection is not a dev dependency yet: installing it is a change to composer.json and needs the user's approval."
            )
        if engine["recommended"] == "infection" and php["infection_installed"] and not php["vendor_bin_infection"]:
            notes.append(
                "Infection is declared but vendor/bin/infection is missing: dependencies are not installed. Ask before running composer install."
            )
        if engine["recommended"] == "pest":
            if not php["vendor_bin_pest"]:
                notes.append(
                    "Pest is declared but vendor/bin/pest is missing: dependencies are not installed. Ask before running composer install."
                )
            if php["pest_test_files"] == 0 and php["phpunit_class_test_files"]:
                notes.append(
                    "The tests are PHPUnit classes. Pest can run them, but never convert them to Pest syntax just to enable mutation testing."
                )
            if not php["pest_scoping_calls"]:
                notes.append(
                    "No covers() or mutates() calls found: Pest then needs --path, --class or --everything to scope the run (see references/pest.md)."
                )
        if php["pest_declared"] and php["pest_mutation_capable"] is False:
            notes.append(
                "Pest %s predates mutation testing (Pest 3). Do not upgrade Pest or migrate tests for this; use Infection."
                % (php["pest_version"] or "?")
            )
        if php["infection_installed"] and not php["infection_config"]:
            notes.append(
                "Infection is installed but there is no infection.json5: create one (see references/infection.md)."
            )
        if php["mocking_libraries"]:
            notes.append(
                "Mocking libraries present (%s): confirm a one-class run kills at least one mutant before trusting any score."
                % ", ".join(php["mocking_libraries"])
            )
    if has_js_tests:
        runner = js["test_runner"]
        if runner.startswith("multiple"):
            notes.append(
                "More than one JavaScript test runner detected: pick the one that runs the tests you care about."
            )
        if not js["package_manager"]:
            notes.append("No lockfile found: do not guess the package manager; ask.")
        mocha = js["installed_versions"].get("mocha")
        mocha_runner = js["installed_versions"].get("@stryker-mutator/mocha-runner")
        if mocha and mocha.split(".")[0] == "12" and not php_ge(mocha_runner, "10.2.0"):
            notes.append(
                "Mocha %s is installed with @stryker-mutator/mocha-runner %s: runner 10.1.1 failed to load with Mocha 12.0.3 and 10.2.0 works with it (both verified). Use runner 10.2.0 or newer, with the same @stryker-mutator/core version, and run a dry run first."
                % (mocha, mocha_runner or "not installed")
            )
        if js["stryker_installed"] and not js["stryker_config"]:
            notes.append(
                "Stryker is installed but there is no stryker.config.*: create one (see references/stryker.md)."
            )
        if not js["stryker_installed"]:
            notes.append(
                "StrykerJS is not a dev dependency yet: installing it changes package.json and the lockfile and needs the user's approval."
            )
        elif js["stryker_command"] is None:
            notes.append(
                "StrykerJS is declared but not installed locally (no node_modules/.bin/stryker): ask before installing dependencies "
                "with the lockfile's own manager. Never use npx without --no-install, bunx, pnpm dlx or yarn dlx: they download."
            )
    if report["git"]["dirty_files"]:
        notes.append(
            "The working tree has uncommitted changes: mutation runs write reports and temp directories; keep the tree clean to see what the skill changes."
        )
    return blockers, notes


def build(root):
    report = {
        "root": str(root),
        "omeka": detect_omeka(root),
        "php": detect_php(root),
        "js": detect_js(root),
        "environment": detect_environment(root),
        "existing_reports": detect_coverage_reports(root),
        "local_php": local_php(),
        "git": git_state(root),
        "resources": {"cpu_count": os.cpu_count()},
    }
    report["blockers"], report["notes"] = judge(report)
    return report


def summary(report):
    php, js, omeka = report["php"], report["js"], report["omeka"]
    lines = [
        "project: %s %s (Omeka S constraint %s)"
        % (omeka["kind"], omeka["name"] or "?", omeka["omeka_version_constraint"] or "unknown"),
        "PHP:  phpunit config=%s, tests=%s, level=%s, infection=%s"
        % (
            php["phpunit_config"] or "none",
            ",".join(php["test_directories"]) or "none",
            php["test_level"],
            (php["infection_version"] or "installed")
            if php["vendor_bin_infection"]
            else ("declared, not installed" if php["infection_installed"] else "not installed"),
        ),
        "JS:   runner=%s, package manager=%s, stryker=%s, run with: %s"
        % (
            js["test_runner"],
            js["package_manager"] or "unknown",
            ("installed" if js["stryker_command"] else "declared, not installed")
            if js["stryker_installed"]
            else "not installed",
            js["stryker_command"] or "(not installed locally)",
        ),
        "PHP engine: %s (%s)" % (php["engine"]["recommended"], php["engine"]["reason"])
        if php["phpunit_config"] or php["test_directories"]
        else "PHP engine: n/a (no PHP tests)",
        "local PHP: %s" % (json.dumps(report["local_php"]) if report["local_php"] else "not found"),
        "compose services: %s" % (", ".join(report["environment"]["compose_services"]) or "none"),
    ]
    for item in report["blockers"]:
        lines.append("BLOCKER: " + item)
    for item in report["notes"]:
        lines.append("note: " + item)
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("project", nargs="?", default=".")
    parser.add_argument(
        "--json", action="store_true", help="print the full JSON report (default is a short summary plus JSON)"
    )
    args = parser.parse_args(argv)
    root = Path(args.project).resolve()
    if not root.is_dir():
        print("error: %s is not a directory" % root, file=sys.stderr)
        return 2
    report = build(root)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(summary(report))
        print()
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
