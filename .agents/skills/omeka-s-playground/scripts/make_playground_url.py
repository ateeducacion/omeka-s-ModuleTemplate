#!/usr/bin/env python3
"""Build an Omeka S Playground link from a Blueprint file (standard library only).

Usage: make_playground_url.py BLUEPRINT.json[c] [--base URL]

The blueprint is embedded in the URL as plain base64url JSON (`?blueprint=`), which
the Playground accepts. Limits: URLs have length limits, and an embedded blueprint has no
root, so relative `source`/`$import` paths cannot be resolved; use absolute https URLs
(or host the blueprint and use `?blueprint-url=`) when the blueprint refers to other files.
Nothing is uploaded: the data stays in the link. Do not embed secrets.
"""

import argparse
import base64
import json
import re
import sys
import urllib.parse

DEFAULT_BASE = "https://ateeducacion.github.io/omeka-s-playground/"
MAX_URL = 8000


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


def _contains_key(value, name):
    if isinstance(value, dict):
        return any(name in str(k).lower() or _contains_key(v, name) for k, v in value.items())
    if isinstance(value, list):
        return any(_contains_key(v, name) for v in value)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("blueprint")
    parser.add_argument("--base", default=DEFAULT_BASE)
    args = parser.parse_args()
    try:
        with open(args.blueprint, "r", encoding="utf-8") as handle:
            data = json.loads(strip_jsonc(handle.read()))
    except (OSError, ValueError) as error:
        print("cannot read blueprint: %s" % error, file=sys.stderr)
        return 2
    base = urllib.parse.urlsplit(args.base)
    if base.scheme not in ("http", "https") or not base.netloc:
        print("--base must be an http(s) URL", file=sys.stderr)
        return 2
    if _contains_key(data, "password") or _contains_key(data, "credential"):
        print(
            "warning: the blueprint contains a password/credential field; the link embeds the whole blueprint "
            "and anyone with the link can read it. Do not share it.",
            file=sys.stderr,
        )
    compact = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    payload = base64.urlsafe_b64encode(compact).decode("ascii").rstrip("=")
    url = "%s?blueprint=%s" % (args.base.rstrip("/") + "/", payload)
    if len(url) > MAX_URL:
        print(
            "warning: URL is %d characters; some browsers/services truncate long links. "
            "Host the blueprint and use ?blueprint-url= instead." % len(url),
            file=sys.stderr,
        )
    print(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
