"""Read-only comparison of selected lines against a separately pinned earlier edition.

The digest must come from outside the candidate. This checks structure and
literal retention, not authorization, rendered layout or semantic equivalence.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import stat


def require(ok, code):
    if not ok:
        raise ValueError(code)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate-key")
    return dict(pairs)


def local_file(root, name):
    require(isinstance(name, str) and not re.search(r"[:\\\x00-\x1f]", name), "path")
    path = root
    for part in name.split("/"):
        require(part not in ("", ".", "..") and part == part.rstrip(" ."), "path")
        path /= part
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, "link")
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and path.resolve(strict=True).is_relative_to(root), "file")
    return path


def pinned(path, digest):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "digest")
    return raw.decode("utf-8-sig")


def visible_lines(text):
    """Keep original line numbers. Handle multiline comments and fenced code."""
    fence = ""
    comment = False
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence) + r"[ \t]*", stripped):
                fence = ""
            continue
        if not comment and (start := re.match(r"\x60{3,}|~{3,}", stripped)):
            fence = start.group()
            continue
        parts = []
        while line:
            left, sep, line = line.partition("-->" if comment else "<!--")
            if not comment:
                parts.append(left)
            if sep:
                comment = not comment
        body = "".join(parts).strip()
        if body and not re.match(r"^(?: {4}|\t)", "".join(parts)):
            yield number, body


def compare(root: Path, contract, sha256, scope, revision, candidate):
    root = root.resolve(strict=True)
    manifest = local_file(root, contract)
    data = json.loads(pinned(manifest, sha256), object_pairs_hook=unique)
    require(isinstance(data, dict) and set(data) == {
        "scope", "base", "revision", "snapshot", "snapshot_sha256", "lines", "changes"
    }, "contract")
    token = r"[A-Za-z0-9][A-Za-z0-9_.-]*"
    require(re.fullmatch(token + "/" + token, scope) and scope == data["scope"], "scope")
    require(isinstance(data["base"], str) and re.fullmatch(token, data["base"]) and
            re.fullmatch(token, revision) and revision == data["revision"] != data["base"], "revision")
    before = local_file(root, data["snapshot"])
    after = local_file(root, candidate)
    require(len({manifest, before, after}) == 3 and not before.samefile(after), "self")
    original = dict(visible_lines(pinned(before, data["snapshot_sha256"])))
    lines = data["lines"]
    require(isinstance(lines, list) and lines and
            all(type(n) is int and n in original for n in lines) and
            len(set(lines)) == len(lines), "lines")
    expected = {n: original[n] for n in lines}
    changes = data["changes"]
    require(isinstance(changes, list), "changes")
    actions = {}
    for item in changes:
        require(isinstance(item, dict) and set(item) == {
            "line", "kind", "scope", "revision", "reason", "evidence", "evidence_sha256", "replacement"
        }, "change")
        n = item["line"]
        require(type(n) is int and n in expected and n not in actions, "changed-line")
        require(item["scope"] == scope and item["revision"] == revision and
                item["kind"] in ("temporary", "permanent"), "change-scope")
        require(all(isinstance(item[k], str) and item[k].strip() for k in ("reason", "replacement"))
                and item["replacement"].strip() != original[n], "reason-or-replacement")
        proof = local_file(root, item["evidence"])
        require(all(not proof.samefile(path) for path in (manifest, before, after))
                and any(visible_lines(pinned(proof, item["evidence_sha256"]))), "evidence")
        actions[n] = item["kind"]
        expected[n] = item["replacement"].strip()

    available = Counter(line for _, line in visible_lines(after.read_text(encoding="utf-8-sig")))
    missing = []
    for n, line in expected.items():
        if available[line] < 1:
            missing.append(n)
        else:
            available[line] -= 1
    return {"ok": not missing, "checked": len(expected), "missing_snapshot_lines": missing,
            "temporary": sorted(n for n, k in actions.items() if k == "temporary"),
            "permanent": sorted(n for n, k in actions.items() if k == "permanent"),
            "semantic_review_required": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    for key in ("contract", "sha256", "scope", "revision", "candidate"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    try:
        report = compare(**vars(args))
    except (OSError, ValueError, RuntimeError, OverflowError):
        # Suppress file contents, private paths and parser diagnostics.
        report = {"ok": False, "error": "invalid contract, pin, scope or file", "semantic_review_required": True}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
