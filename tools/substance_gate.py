#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Orthogonal Form x Substance Gate Checker (`substance_gate.py`).

Prevents Goodhart's Law / single-axis gate hollowing-out (where multi-agent teams pass
container/layout/pixel/no-scroll gates 100% green by delivering a zero-code toy shell,
inventing pseudo-syntax placeholders, or linking back to deprecated drafts).

Zero third-party dependencies; cp1252-safe stdout for Windows & CI environments.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Sequence

LINK_ATTR_RE = re.compile(
    r"""(?:href|src|action)\s*=\s*["']([^"']+)["']|\[[^\]]*\]\(([^)\s]+)\)""",
    re.IGNORECASE,
)


def _collect_target_files(targets: Sequence[str], extensions: Sequence[str] | None = None) -> list[Path]:
    allowed = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in (extensions or [])}
    out: list[Path] = []
    seen: set[Path] = set()
    for raw in targets:
        p = Path(raw)
        candidates: list[Path] = []
        if p.is_file():
            candidates.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file():
                    if not allowed or child.suffix.lower() in allowed:
                        candidates.append(child)
        else:
            for matched in sorted(glob.glob(raw, recursive=True)):
                mp = Path(matched)
                if mp.is_file():
                    candidates.append(mp)
        for c in candidates:
            rc = c.resolve()
            if rc not in seen:
                seen.add(rc)
                out.append(c)
    return out


def evaluate_substance(
    targets: Sequence[str],
    root_dir: str | None = None,
    require_anchors: Sequence[str] = (),
    min_anchor_groups: int | None = None,
    forbid_patterns: Sequence[str] = (),
    forbid_links: Sequence[str] = (),
    require_artifacts: Sequence[str] = (),
    min_artifact_bytes: int = 32,
    extensions: Sequence[str] | None = None,
) -> dict:
    """Evaluate domain substance anchors, forbidden placeholders/back-links, and companion artifacts."""
    base = Path(root_dir).resolve() if root_dir else Path.cwd().resolve()
    resolved_targets = [str(base / t) if not os.path.isabs(t) else t for t in targets]
    files = _collect_target_files(resolved_targets, extensions=extensions)

    errors: list[str] = []
    if not files:
        errors.append("NO_TARGET_FILES_FOUND")

    anchor_regexes = [(pat, re.compile(pat, re.MULTILINE)) for pat in require_anchors]
    forbid_regexes = [(pat, re.compile(pat, re.MULTILINE)) for pat in forbid_patterns]
    forbid_link_regexes = [(pat, re.compile(pat, re.IGNORECASE)) for pat in forbid_links]

    anchor_hits: dict[str, int] = {pat: 0 for pat in require_anchors}
    forbidden_hits: list[dict] = []
    forbidden_link_hits: list[dict] = []

    for fpath in files:
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"READ_ERROR:{fpath}:{exc}")
            continue

        for pat, rx in anchor_regexes:
            anchor_hits[pat] += len(rx.findall(text))

        for pat, rx in forbid_regexes:
            for m in rx.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                forbidden_hits.append(
                    {"file": str(fpath), "line": line_no, "pattern": pat, "snippet": m.group(0)[:80]}
                )

        if forbid_link_regexes:
            for lm in LINK_ATTR_RE.finditer(text):
                link_val = lm.group(1) or lm.group(2) or ""
                if not link_val:
                    continue
                line_no = text.count("\n", 0, lm.start()) + 1
                for pat, rx in forbid_link_regexes:
                    if rx.search(link_val):
                        forbidden_link_hits.append(
                            {"file": str(fpath), "line": line_no, "pattern": pat, "link": link_val[:120]}
                        )

    matched_anchor_groups = sum(1 for _, cnt in anchor_hits.items() if cnt > 0)
    required_groups = (
        len(require_anchors)
        if min_anchor_groups is None
        else max(0, min(int(min_anchor_groups), len(require_anchors)))
    )

    if require_anchors and matched_anchor_groups < required_groups:
        missing_pats = [pat for pat, cnt in anchor_hits.items() if cnt == 0]
        errors.append(
            f"SUBSTANCE_ANCHORS_BELOW_FLOOR:matched={matched_anchor_groups}/{required_groups}:missing={missing_pats}"
        )

    if forbidden_hits:
        errors.append(f"FORBIDDEN_PLACEHOLDER_OR_TAX_FOUND:count={len(forbidden_hits)}")

    if forbidden_link_hits:
        errors.append(f"FORBIDDEN_LEGACY_FALLBACK_LINK_FOUND:count={len(forbidden_link_hits)}")

    artifact_results: list[dict] = []
    missing_artifacts: list[str] = []
    for spec in require_artifacts:
        pattern_path = str(base / spec) if not os.path.isabs(spec) else spec
        matches = [Path(m) for m in sorted(glob.glob(pattern_path, recursive=True)) if Path(m).is_file()]
        if not matches and Path(pattern_path).is_file():
            matches = [Path(pattern_path)]
        valid_matches = [m for m in matches if m.stat().st_size >= min_artifact_bytes]
        artifact_results.append(
            {
                "spec": spec,
                "matched_files": len(valid_matches),
                "min_bytes": min_artifact_bytes,
            }
        )
        if not valid_matches:
            missing_artifacts.append(spec)

    if missing_artifacts:
        errors.append(f"MISSING_COMPANION_ARTIFACTS:{missing_artifacts}")

    ok = len(errors) == 0
    return {
        "ok": ok,
        "exit_code": 0 if ok else 1,
        "checked_files": len(files),
        "anchor_groups_matched": matched_anchor_groups,
        "anchor_groups_required": required_groups,
        "anchor_hits": anchor_hits,
        "forbidden_hits": forbidden_hits,
        "forbidden_link_hits": forbidden_link_hits,
        "artifacts": artifact_results,
        "missing_artifacts": missing_artifacts,
        "errors": errors,
    }


def run_selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="aaw-substance-gate-") as tmp:
        root = Path(tmp)
        (root / "v5_hollow").mkdir()
        (root / "v6_real").mkdir()
        (root / "scenes").mkdir()
        (root / "scripts").mkdir()

        # Case 1 (Adversarial Hollow Shell): passes pixel layout, 0 engine APIs, links back to old v4, empty textarea tax
        (root / "v5_hollow" / "index.html").write_text(
            "<html><body><h1>Slide 1: 2.4 - 1.6 = 0.8</h1>"
            "<input type='range' min='0' max='3'>"
            "<textarea placeholder='Write self reflection'></textarea>"
            "<a href='../v4_legacy/long_page.html' target='_blank'>Lesson 2</a>"
            "</body></html>\n",
            encoding="utf-8",
        )

        hollow_res = evaluate_substance(
            targets=["v5_hollow"],
            root_dir=str(root),
            require_anchors=[r"\bPlayableDirector\b", r"\bSignalReceiver\b"],
            forbid_patterns=[r"<textarea\b", r"pseudo-syntax:"],
            forbid_links=[r"v4_legacy"],
            require_artifacts=["scenes/*.unity", "scripts/*.cs"],
            extensions=[".html", ".js"],
        )
        assert not hollow_res["ok"] and hollow_res["exit_code"] == 1, f"hollow shell must fail: {hollow_res}"
        assert hollow_res["anchor_groups_matched"] == 0
        assert len(hollow_res["forbidden_hits"]) == 1
        assert len(hollow_res["forbidden_link_hits"]) == 1
        assert len(hollow_res["missing_artifacts"]) == 2

        # Case 2 (Authentic Domain Delivery): real engine symbols, real companion scene & C# script, zero legacy jump
        (root / "scenes" / "TimelineSignalMinimal.unity").write_text(
            "%YAML 1.1\n--- !u!1 &100\nGameObject:\n  m_Name: DirectorRoot\n",
            encoding="utf-8",
        )
        (root / "scripts" / "SlashSignalDemo.cs").write_text(
            "using UnityEngine;\nusing UnityEngine.Playables;\n"
            "public class SlashSignalDemo : MonoBehaviour { public PlayableDirector director; }\n",
            encoding="utf-8",
        )
        (root / "v6_real" / "index.html").write_text(
            "<html><body><h1>Timeline Dual-Clock & Signal</h1>"
            "<pre><code>director = GetComponent&lt;PlayableDirector&gt;(); // SignalReceiver bound</code></pre>"
            "<span class='badge'>Pending Lesson</span>"
            "</body></html>\n",
            encoding="utf-8",
        )

        real_res = evaluate_substance(
            targets=["v6_real"],
            root_dir=str(root),
            require_anchors=[r"\bPlayableDirector\b", r"\bSignalReceiver\b"],
            forbid_patterns=[r"<textarea\b", r"pseudo-syntax:"],
            forbid_links=[r"v4_legacy"],
            require_artifacts=["scenes/*.unity", "scripts/*.cs"],
            extensions=[".html", ".js"],
        )
        assert real_res["ok"] and real_res["exit_code"] == 0, f"authentic delivery must pass: {real_res}"
        assert real_res["anchor_groups_matched"] == 2

        # Case 3 (Subprocess CLI exit-code assertion for both negative=1 and positive=0)
        p_fail = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).resolve()),
                "--root",
                str(root),
                "--target",
                "v5_hollow",
                "--require-anchor",
                r"\bPlayableDirector\b",
                "--forbid-link",
                "v4_legacy",
            ],
            capture_output=True,
            text=True,
        )
        assert p_fail.returncode == 1, f"CLI must exit 1 on hollow artifact, got {p_fail.returncode}"

        p_pass = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).resolve()),
                "--root",
                str(root),
                "--target",
                "v6_real",
                "--require-anchor",
                r"\bPlayableDirector\b",
                "--require-artifact",
                "scripts/*.cs",
            ],
            capture_output=True,
            text=True,
        )
        assert p_pass.returncode == 0, f"CLI must exit 0 on authentic artifact, got {p_pass.returncode}"

    print(json.dumps({"selftest": "PASS", "cases": 6}, ensure_ascii=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Orthogonal Form x Substance gate checker (prevents hollow-shell Goodhart passes)."
    )
    ap.add_argument("--selftest", action="store_true", help="Run built-in positive/negative self-tests")
    ap.add_argument("--root", default=None, help="Workspace root directory for relative targets and artifacts")
    ap.add_argument("--target", action="append", default=[], help="Target file, directory, or glob (repeatable)")
    ap.add_argument("--ext", action="append", default=[], help="Optional file extensions filter when target is a dir")
    ap.add_argument("--require-anchor", action="append", default=[], help="Required domain regex anchor (repeatable)")
    ap.add_argument("--min-anchor-groups", type=int, default=None, help="Minimum anchor groups that must match")
    ap.add_argument("--forbid-pattern", action="append", default=[], help="Forbidden placeholder/tax regex (repeatable)")
    ap.add_argument("--forbid-link", action="append", default=[], help="Forbidden legacy fallback href/link regex")
    ap.add_argument("--require-artifact", action="append", default=[], help="Required companion file/glob (repeatable)")
    ap.add_argument("--min-artifact-bytes", type=int, default=32, help="Minimum size in bytes for required artifacts")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.selftest:
        return run_selftest()
    if not args.target:
        ap.error("--target is required unless --selftest is specified")
    report = evaluate_substance(
        targets=args.target,
        root_dir=args.root,
        require_anchors=args.require_anchor,
        min_anchor_groups=args.min_anchor_groups,
        forbid_patterns=args.forbid_pattern,
        forbid_links=args.forbid_link,
        require_artifacts=args.require_artifact,
        min_artifact_bytes=args.min_artifact_bytes,
        extensions=args.ext or None,
    )
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
