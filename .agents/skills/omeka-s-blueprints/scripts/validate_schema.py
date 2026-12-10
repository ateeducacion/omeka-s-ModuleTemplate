#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema==4.23.0"]
# ///
"""Validate an Omeka S Blueprint against the bundled JSON Schema (2020-12).

Usage (from the skill directory; uv creates an isolated environment, nothing is
installed into the system Python):

  uv run scripts/validate_schema.py FILE [--schema PATH] [--json]

Also works with `pipx run scripts/validate_schema.py FILE`, or with plain `python3`
when `jsonschema` is already importable. Accepts .jsonc (comments, trailing commas).
This checks the schema only; `omeka-s-cli blueprint:validate` additionally resolves
$import and cross-references.

Exit codes: 0 valid, 1 schema violations, 2 unreadable input or bad arguments,
3 the jsonschema package is not available.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_SCHEMA = Path(__file__).resolve().parent.parent / "assets" / "schema" / "blueprint-schema.json"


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


def load(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except ValueError:
        return json.loads(strip_jsonc(text))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.strip().splitlines()[0],
        epilog="Exit codes: 0 valid, 1 invalid, 2 bad input, 3 jsonschema missing.",
    )
    parser.add_argument("file")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA))
    parser.add_argument("--json", action="store_true", help="print machine-readable results to stdout")
    args = parser.parse_args(argv)
    try:
        document = load(args.file)
        schema = load(args.schema)
    except (OSError, ValueError) as error:
        print("cannot read input: %s" % error, file=sys.stderr)
        return 2
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        print(
            "The jsonschema package is not available. Run: uv run scripts/validate_schema.py FILE (or pipx run).",
            file=sys.stderr,
        )
        return 3
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(document), key=lambda e: list(map(str, e.absolute_path)))
    problems = [{"path": "/" + "/".join(map(str, e.absolute_path)), "message": e.message} for e in errors]
    if args.json:
        print(json.dumps({"valid": not problems, "errors": problems}, indent=2))
    else:
        for problem in problems:
            print("INVALID %s: %s" % (problem["path"], problem["message"][:300]))
        if not problems:
            print("valid")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
