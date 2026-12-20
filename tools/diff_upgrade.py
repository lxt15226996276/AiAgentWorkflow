#!/usr/bin/env python3
"""只读比对下游项目与当前 AiAgentWorkflow 母版的版本与缺失文件差异（绝不覆盖下游文件）。"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

FRAMEWORK_ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE_DIR = FRAMEWORK_ROOT / "framework" / "project-template"


def read_framework_version() -> str:
    vf = FRAMEWORK_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Inspect version and template delta between AiAgentWorkflow master and a target project.")
    parser.add_argument("--target", required=True, help="下游项目根目录")
    args = parser.parse_args(argv)

    target = pathlib.Path(args.target).resolve()
    ledger_path = target / "workflow.profile.json"
    master_ver = read_framework_version()
    target_ver = "unknown"
    target_mode = "unknown"
    target_profile = "unknown"
    if ledger_path.exists():
        try:
            data = json.loads(ledger_path.read_text(encoding="utf-8"))
            target_ver = str(data.get("framework_version", "unknown"))
            target_mode = str(data.get("mode", "unknown"))
            target_profile = str(data.get("stack_profile", data.get("name", "unknown")))
        except Exception:
            pass

    missing_template_files: list[str] = []
    existing_template_files: list[str] = []
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATE_DIR).as_posix()
        if (target / rel).exists():
            existing_template_files.append(rel)
        else:
            missing_template_files.append(rel)

    report = {
        "master_version": master_ver,
        "target_root": str(target),
        "target_framework_version": target_ver,
        "target_mode": target_mode,
        "target_profile": target_profile,
        "upgrade_needed": target_ver != master_ver or bool(missing_template_files),
        "missing_template_files": missing_template_files,
        "existing_template_count": len(existing_template_files),
        "safe_next_step": (
            f"python {(FRAMEWORK_ROOT / 'tools' / 'init_project.py').as_posix()} --target {target.as_posix()} --name <NAME> --skip-existing --dry-run"
            if missing_template_files
            else "对照 CHANGELOG.md 按需增量合并规则条目（严禁覆盖 session-active.md / pitfall-log.md）。"
        ),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
