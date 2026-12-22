#!/usr/bin/env python3
"""只读比对下游项目与当前 AiAgentWorkflow 母版的版本、缺失文件与内容漂移差异（绝不覆盖下游文件）。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys

FRAMEWORK_ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE_DIR = FRAMEWORK_ROOT / "framework" / "project-template"
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
VALID_MODES = ("learning", "prototype", "replicate", "brownfield")


def read_framework_version() -> str:
    vf = FRAMEWORK_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_diff_report(target: pathlib.Path, template_dir: pathlib.Path = TEMPLATE_DIR) -> dict:
    target = target.resolve()
    ledger_path = target / "workflow.profile.json"
    master_ver = read_framework_version()
    target_ver = "unknown"
    target_mode = "unknown"
    target_profile = "unknown"
    target_name = ""
    managed_files: dict[str, dict] = {}
    if ledger_path.exists():
        try:
            data = json.loads(ledger_path.read_text(encoding="utf-8"))
            target_ver = str(data.get("framework_version", "unknown"))
            target_mode = str(data.get("mode", "unknown"))
            target_profile = str(data.get("stack_profile") or "unknown")
            target_name = str(data.get("name", "")).strip()
            mf = data.get("managed_files")
            if isinstance(mf, dict):
                managed_files = {str(k): v for k, v in mf.items() if isinstance(v, dict)}
        except Exception:
            pass

    missing_template_files: list[str] = []
    existing_template_files: list[str] = []
    template_drifted_files: list[str] = []
    locally_modified_files: list[str] = []
    untracked_content_drifted_files: list[str] = []
    unverifiable_legacy_template_files: list[str] = []

    for src in sorted(template_dir.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(template_dir).as_posix()
        dst = target / rel
        if not dst.exists():
            missing_template_files.append(rel)
            continue
        existing_template_files.append(rel)
        src_bytes = src.read_bytes()
        dst_bytes = dst.read_bytes()
        master_sha = _sha256_bytes(src_bytes)
        dst_sha = _sha256_bytes(dst_bytes)
        rec = managed_files.get(rel)
        if rec:
            rec_tpl_sha = str(rec.get("template_sha256") or "")
            rec_inst_sha = str(rec.get("sha256") or "")
            if rec_tpl_sha and master_sha != rec_tpl_sha:
                template_drifted_files.append(rel)
            if rec_inst_sha and dst_sha != rec_inst_sha:
                locally_modified_files.append(rel)
        else:
            try:
                has_placeholder = bool(PLACEHOLDER_RE.search(src_bytes.decode("utf-8")))
            except UnicodeDecodeError:
                has_placeholder = False
            if has_placeholder:
                unverifiable_legacy_template_files.append(rel)
            elif dst_sha != master_sha:
                untracked_content_drifted_files.append(rel)

    name_arg = f'"{target_name}"' if target_name else "<NAME>"
    cmd_parts = [
        "python",
        (FRAMEWORK_ROOT / "tools" / "init_project.py").as_posix(),
        "--target",
        target.as_posix(),
        "--name",
        name_arg,
    ]
    if target_profile and target_profile != "unknown":
        cmd_parts.extend(["--profile", target_profile])
    if target_mode in VALID_MODES:
        cmd_parts.extend(["--mode", target_mode])
    cmd_parts.extend(["--skip-existing", "--dry-run"])

    upgrade_needed = (
        target_ver != master_ver
        or bool(missing_template_files)
        or bool(template_drifted_files)
        or bool(untracked_content_drifted_files)
    )
    return {
        "master_version": master_ver,
        "target_root": str(target),
        "target_framework_version": target_ver,
        "target_mode": target_mode,
        "target_profile": target_profile,
        "upgrade_needed": upgrade_needed,
        "missing_template_files": missing_template_files,
        "template_drifted_files": template_drifted_files,
        "locally_modified_files": locally_modified_files,
        "untracked_content_drifted_files": untracked_content_drifted_files,
        "unverifiable_legacy_template_files": unverifiable_legacy_template_files,
        "existing_template_count": len(existing_template_files),
        "safe_next_step": (
            " ".join(cmd_parts)
            if missing_template_files
            else "对照 CHANGELOG.md 与漂移清单按需增量合并规则条目（严禁覆盖 session-active.md / pitfall-log.md）。"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Inspect version, missing files, and template content drift between AiAgentWorkflow master and a target project.")
    parser.add_argument("--target", required=True, help="下游项目根目录")
    args = parser.parse_args(argv)
    report = build_diff_report(pathlib.Path(args.target))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
