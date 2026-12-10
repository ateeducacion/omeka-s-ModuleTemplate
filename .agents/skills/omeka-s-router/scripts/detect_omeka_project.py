#!/usr/bin/env python3
"""Classify a directory as an Omeka S installation, module, theme, blueprint, etc.

Read-only. Standard library only (Python 3.8+). Prints JSON to stdout.

Usage: detect_omeka_project.py [PATH] [--max-depth N]

Exit codes: 0 classified (kinds may be ["unknown"]), 2 invalid path or arguments.
Omeka Classic (a different product) is reported as kind "omeka-classic" with no suggested skills.

Heuristics are file-based and deliberately conservative. A directory can match
several kinds at once (for example a module repository that ships a blueprint
and a Dockerfile). Every finding lists the evidence that triggered it.
"""

import argparse
import configparser
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "__pycache__", "files", "logs"}
BLUEPRINT_SCHEMA_HINT = "omeka-s-blueprints"


def read_text(path, limit=200_000):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return ""


def read_ini(path):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(read_text(path))
    except configparser.Error:
        return {}
    return {
        section: {key: value.strip().strip('"').strip("'") for key, value in parser.items(section)}
        for section in parser.sections()
    }


def exists(root, *parts):
    return os.path.exists(os.path.join(root, *parts))


def detect_core(root):
    needed = ["bootstrap.php", os.path.join("application", "config", "application.config.php")]
    if not all(exists(root, n) for n in needed):
        return None
    evidence = list(needed)
    version = None
    match = re.search(r"const\s+VERSION\s*=\s*'([^']+)'", read_text(os.path.join(root, "application", "Module.php")))
    if match:
        version = match.group(1)
        evidence.append("application/Module.php VERSION")
    return {
        "kind": "omeka-s-core",
        "version": version,
        "has_modules_dir": exists(root, "modules"),
        "has_themes_dir": exists(root, "themes"),
        "database_ini_present": exists(root, "config", "database.ini"),
        "evidence": evidence,
    }


def detect_module(root):
    ini_path = os.path.join(root, "config", "module.ini")
    if not os.path.isfile(ini_path) or not os.path.isfile(os.path.join(root, "Module.php")):
        return None
    info = read_ini(ini_path).get("info", {})
    module_php = read_text(os.path.join(root, "Module.php"))
    return {
        "kind": "omeka-s-module",
        "name": info.get("name"),
        "version": info.get("version"),
        "omeka_version_constraint": info.get("omeka_version_constraint"),
        "configurable": info.get("configurable"),
        "extends_abstract_module": "AbstractModule" in module_php,
        "has_composer_json": exists(root, "composer.json"),
        "tests": [p for p in ("test/phpunit.xml", "phpunit.xml", "phpunit.xml.dist", "tests") if exists(root, p)],
        "has_language_dir": exists(root, "language"),
        "evidence": ["config/module.ini", "Module.php"],
    }


def detect_theme(root):
    ini_path = os.path.join(root, "config", "theme.ini")
    if not os.path.isfile(ini_path):
        return None
    info = read_ini(ini_path).get("info", {})
    return {
        "kind": "omeka-s-theme",
        "name": info.get("name"),
        "version": info.get("version"),
        "omeka_version_constraint": info.get("omeka_version_constraint"),
        "has_layout": exists(root, "view", "layout", "layout.phtml"),
        "has_theme_config": "config" in read_ini(ini_path),
        "has_asset_dir": exists(root, "asset"),
        "evidence": ["config/theme.ini"],
    }


def detect_classic(root):
    """Omeka Classic plugins have plugin.ini plus a *Plugin.php class; its core has application/models/Item.php."""
    evidence = []
    if exists(root, "plugin.ini") and any(n.endswith("Plugin.php") for n in os.listdir(root)):
        evidence.append("plugin.ini + *Plugin.php")
    if exists(root, "application", "models", "Item.php") and exists(root, "application", "libraries", "Omeka"):
        evidence.append("application/models/Item.php + application/libraries/Omeka")
    if not evidence:
        return None
    return {
        "kind": "omeka-classic",
        "evidence": evidence,
        "note": "Omeka Classic is a different product. The omeka-s-* skills do not apply.",
    }


def looks_like_blueprint(path):
    name = os.path.basename(path).lower()
    if not name.endswith((".json", ".jsonc")):
        return False
    if ".blueprint." in name or name in ("blueprint.json", "blueprint.jsonc"):
        return True
    head = read_text(path, 4000)
    return BLUEPRINT_SCHEMA_HINT in head and "$schema" in head


def walk(root, max_depth):
    base_depth = root.rstrip(os.sep).count(os.sep)
    for current, dirs, files in os.walk(root):
        depth = current.count(os.sep) - base_depth
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS] if depth < max_depth else []
        yield current, files


def detect_misc(root, max_depth):
    blueprints, dockerfiles, compose, cli_ext = [], [], [], []
    for current, files in walk(root, max_depth):
        for name in files:
            path = os.path.join(current, name)
            rel = os.path.relpath(path, root)
            if looks_like_blueprint(path):
                blueprints.append(rel)
            lowered = name.lower()
            if lowered.startswith("dockerfile") and re.search(r"omeka", read_text(path, 20000), re.I):
                dockerfiles.append(rel)
            if lowered in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml") and re.search(
                r"omeka", read_text(path, 20000), re.I
            ):
                compose.append(rel)
            if name == "module.config.php" and "omeka_s_cli" in read_text(path, 50000):
                cli_ext.append(rel)
    composer = read_text(os.path.join(root, "composer.json"), 50000)
    if "omeka-s-contrib/omeka-s-cli-extension" in composer:
        cli_ext.append("composer.json")
    findings = []
    if blueprints:
        findings.append({"kind": "omeka-s-blueprint", "files": sorted(blueprints)[:20], "count": len(blueprints)})
    if cli_ext:
        findings.append({"kind": "omeka-s-cli-extension", "evidence": sorted(set(cli_ext))})
    if dockerfiles or compose:
        findings.append({"kind": "omeka-s-docker", "dockerfiles": sorted(dockerfiles), "compose": sorted(compose)})
    return findings


def detect_tooling(root):
    tooling = {}
    for key, path in (
        ("composer", "composer.json"),
        ("npm", "package.json"),
        ("makefile", "Makefile"),
        ("github_actions", ".github/workflows"),
        ("playwright", "playwright.config.ts"),
        ("playwright_js", "playwright.config.js"),
    ):
        if exists(root, path):
            tooling[key] = True
    return tooling


def has_js_test_runner(root):
    try:
        package = json.loads(read_text(os.path.join(root, "package.json")))
    except ValueError:
        return False
    deps = {}
    for key in ("dependencies", "devDependencies"):
        deps.update(package.get(key) or {})
    return any(name in deps for name in ("vitest", "jest", "mocha"))


def route(kinds, findings=None, root=None):
    """Suggested skills. Mutation testing is only suggested when there is already a test suite to measure."""
    table = {
        "omeka-s-core": ["omeka-s-cli", "omeka-s-rest-api", "omeka-s-security", "omeka-s-docker"],
        "omeka-s-module": ["omeka-s-module-development", "omeka-s-testing", "omeka-s-security"],
        "omeka-s-theme": ["omeka-s-theme-development", "omeka-s-security"],
        "omeka-s-blueprint": ["omeka-s-blueprints", "omeka-s-cli", "omeka-s-playground"],
        "omeka-s-cli-extension": ["omeka-s-cli-extension", "omeka-s-module-development"],
        "omeka-s-docker": ["omeka-s-docker", "omeka-s-cli"],
    }
    routes = []
    for kind in kinds:
        for skill in table.get(kind, []):
            if skill not in routes:
                routes.append(skill)
    has_tests = any(f.get("kind") == "omeka-s-module" and f.get("tests") for f in findings or [])
    has_tests = has_tests or (root is not None and has_js_test_runner(root))
    if has_tests and ("omeka-s-module" in kinds or "omeka-s-theme" in kinds):
        routes.append("omeka-s-mutation-testing")
    return routes


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--max-depth", type=int, default=3)
    args = parser.parse_args()
    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        print(json.dumps({"error": "not a directory: " + root}), file=sys.stderr)
        return 2
    if not 0 <= args.max_depth <= 10:
        print(json.dumps({"error": "--max-depth must be between 0 and 10"}), file=sys.stderr)
        return 2
    findings = [f for f in (detect_core(root), detect_module(root), detect_theme(root), detect_classic(root)) if f]
    findings.extend(detect_misc(root, args.max_depth))
    kinds = [f["kind"] for f in findings]
    result = {
        "root": root,
        "kinds": kinds or ["unknown"],
        "findings": findings,
        "tooling": detect_tooling(root),
        "suggested_skills": route(kinds, findings, root),
    }
    if kinds == ["omeka-classic"]:
        result["hint"] = "This looks like Omeka Classic, not Omeka S. Do not apply Omeka S guidance."
    elif not kinds:
        result["hint"] = (
            "No Omeka S markers found. Look for config/module.ini, config/theme.ini, "
            "bootstrap.php + application/, *.blueprint.json, or ask the user what this repository is."
        )
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
