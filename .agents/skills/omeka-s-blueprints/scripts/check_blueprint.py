#!/usr/bin/env python3
"""Offline structural pre-check for an Omeka S Blueprint (standard library only).

This is NOT a replacement for real schema validation. It catches the common mistakes
(unknown keys, legacy keys, absolute or escaping paths, bad enums) quickly when no
validator is available. Authoritative validation:

  omeka-s-cli blueprint:validate FILE            # also resolves $import and cross-references
  or a JSON Schema 2020-12 validator with assets/schema/blueprint-schema.json

Accepts .jsonc (// and /* */ comments, trailing commas).
Exit codes: 0 no problems found, 1 problems found, 2 unreadable input.
"""

import argparse
import json
import re
import sys

TOP_LEVEL = {
    "$schema",
    "meta",
    "preferredVersions",
    "install",
    "modules",
    "themes",
    "files",
    "vocabularies",
    "resourceTemplates",
    "settings",
    "users",
    "itemSets",
    "items",
    "sites",
}
MODULE_STATES = {"download", "install", "activate"}
SITE_ROLES = {"viewer", "editor", "admin"}
ON_ERROR = {"fail", "skip"}
LEGACY_TOP = {"login", "landingPage", "debug", "phpConstants", "siteOptions", "site"}


def strip_jsonc(text):
    out, i, n, in_str, esc = [], 0, len(text), False, False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        else:
            out.append(ch)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def bad_path(value):
    if not isinstance(value, str):
        return None
    if re.match(r"^(file|php|data):", value, re.I):
        return "scheme not allowed"
    if value.startswith("/") or value.startswith("\\") or re.match(r"^[A-Za-z]:[\\/]", value):
        return "absolute path not allowed"
    return None


def check_destination(value):
    if not isinstance(value, str) or not value:
        return "destination must be a non-empty string"
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", value):
        return "destination must be relative to the Omeka S root"
    if any(part == ".." for part in re.split(r"[\\/]", value)):
        return "destination must not contain '..'"
    return None


def walk_sources(node, path, problems):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("source", "$import") and isinstance(value, str):
                reason = bad_path(value)
                if reason:
                    problems.append("%s.%s: %s (%s)" % (path, key, reason, value))
            walk_sources(value, "%s.%s" % (path, key), problems)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            walk_sources(value, "%s[%d]" % (path, index), problems)


def check(doc):
    problems = []
    if not isinstance(doc, dict):
        return ["root must be a JSON object"]
    for key in doc:
        if key in LEGACY_TOP:
            problems.append("legacy top-level key '%s': see the shared format (use install.admin / x-playground)" % key)
        elif key not in TOP_LEVEL and not key.startswith("x-"):
            problems.append("unknown top-level key '%s' (only x-* extensions are free-form)" % key)
    for index, module in enumerate(doc.get("modules", [])):
        if isinstance(module, dict):
            state = module.get("state")
            if state is not None and state not in MODULE_STATES:
                problems.append("modules[%d].state must be one of %s" % (index, sorted(MODULE_STATES)))
            if "name" not in module and "$import" not in module:
                problems.append("modules[%d] needs 'name' (or $import)" % index)
    for index, entry in enumerate(doc.get("files", [])):
        if isinstance(entry, dict) and "$import" not in entry:
            reason = check_destination(entry.get("destination"))
            if reason:
                problems.append("files[%d]: %s" % (index, reason))
            if "source" not in entry:
                problems.append("files[%d] needs 'source'" % index)
    admin = (doc.get("install") or {}).get("admin") if isinstance(doc.get("install"), dict) else None
    if isinstance(admin, dict) and "email" not in admin:
        problems.append("install.admin requires 'email'")
    for index, user in enumerate(doc.get("users", [])):
        if isinstance(user, dict) and "$import" not in user:
            if "email" not in user:
                problems.append("users[%d] needs 'email'" % index)
            if user.get("role") == "":
                problems.append("users[%d].role must not be empty" % index)
    for index, site in enumerate(doc.get("sites", [])):
        if not isinstance(site, dict) or "$import" in site:
            continue
        if "title" not in site:
            problems.append("sites[%d] needs 'title'" % index)
        slug = site.get("slug")
        if slug is not None and not re.match(r"^[A-Za-z0-9_-]+$", str(slug)):
            problems.append("sites[%d].slug may only contain letters, digits, '_' and '-'" % index)
        for p, perm in enumerate(site.get("permissions", [])):
            if isinstance(perm, dict) and perm.get("role") not in SITE_ROLES:
                problems.append("sites[%d].permissions[%d].role must be one of %s" % (index, p, sorted(SITE_ROLES)))
    for key in ("itemSets", "items"):
        for index, entry in enumerate(doc.get(key, [])):
            if isinstance(entry, dict) and entry.get("onError") not in (None, *ON_ERROR):
                problems.append("%s[%d].onError must be 'fail' or 'skip'" % (key, index))
    walk_sources({k: v for k, v in doc.items() if k != "$schema"}, "$", problems)
    return problems


def advisories(doc):
    """Advice that does not make a Blueprint invalid (Playground demos need passwords)."""
    users = doc.get("users") if isinstance(doc.get("users"), list) else []
    return [
        "users[%d] sets a password: avoid passwords in blueprints used in production" % index
        for index, user in enumerate(users)
        if isinstance(user, dict) and "password" in user
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.strip().splitlines()[0],
        epilog="Exit codes: 0 no problems found (warnings do not count), 1 problems found, 2 unreadable input.",
    )
    parser.add_argument("file", help="Blueprint file (.json or .jsonc)")
    args = parser.parse_args(argv)
    try:
        with open(args.file, "r", encoding="utf-8") as handle:
            doc = json.loads(strip_jsonc(handle.read()))
    except (OSError, ValueError) as error:
        print("cannot read %s: %s" % (args.file, error), file=sys.stderr)
        return 2
    if not isinstance(doc, dict):
        print("PROBLEM: the top level of a Blueprint must be a JSON object")
        return 1
    try:
        problems = check(doc)
    except (TypeError, AttributeError, KeyError):
        problems = [
            "structure is malformed (a list, object or string is where another type is required); fix the types first"
        ]
    for warning in advisories(doc):
        print("WARNING: " + warning)
    for problem in problems:
        print("PROBLEM: " + problem)
    if problems:
        return 1
    print("No structural problems found (run a real schema validator before deploying).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
