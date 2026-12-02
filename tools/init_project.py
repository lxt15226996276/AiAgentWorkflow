#!/usr/bin/env python3
"""AiAgentWorkflow 项目初始化器：把 `framework/project-template/` 实例化到目标项目。

设计约束：
- 默认**绝不覆盖**目标项目已有文件：发现冲突即列清单并以退出码 2 停止；
  `--skip-existing` 只补齐缺失文件；不提供静默覆盖选项。
- 只替换通用占位符（{{PROJECT_NAME}} / {{PROJECT_ID}} / {{TECH_STACK}} / {{DATE}}），
  其余占位符保留给 AI 或人工按项目实况填写（未知值写 `#待确认`）。
- 读取 `framework/profiles/<name>/profile.json`：`opencode_deny_dirs` 写入 opencode.jsonc 护栏，
  `required_files` / `watch_paths` / `ledger_files` 写入目标项目的 `workflow.profile.json` 接入账本。

用法：
  python tools/init_project.py --target <DIR> --name MyGame --profile unity-2022 --mode brownfield --dry-run
  python tools/init_project.py --target <DIR> --name MyGame --profile unity-2022 --mode brownfield
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import shutil
import sys
from typing import Any

FRAMEWORK_ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE_DIR = FRAMEWORK_ROOT / "framework" / "project-template"
SKILLS_DIR = FRAMEWORK_ROOT / "framework" / "skills"
PROFILES_DIR = FRAMEWORK_ROOT / "framework" / "profiles"
MODES = ("learning", "prototype", "replicate", "brownfield")
CORE_SKILL = "agent-workflow"
TEXT_SUFFIXES = {".md", ".mdc", ".json", ".jsonc", ".txt", ""}


def framework_version() -> str:
    vf = FRAMEWORK_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def load_stack_profile(name: str) -> dict[str, Any]:
    path = PROFILES_DIR / name / "profile.json"
    if not path.exists():
        available = sorted(p.parent.name for p in PROFILES_DIR.glob("*/profile.json"))
        raise SystemExit(f"[init] unknown profile '{name}', available: {available}")
    return json.loads(path.read_text(encoding="utf-8"))


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def plan_copies(codex_skill_dir: bool, extra_skills: list[str]) -> list[tuple[pathlib.Path, str]]:
    """返回 (源文件, 目标相对路径) 列表。"""
    plan: list[tuple[pathlib.Path, str]] = []
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        if src.is_file():
            plan.append((src, src.relative_to(TEMPLATE_DIR).as_posix()))
    skill_roots = [".opencode/skills"] + ([".agents/skills"] if codex_skill_dir else [])
    for skill in [CORE_SKILL, *extra_skills]:
        sdir = SKILLS_DIR / skill
        if not sdir.is_dir():
            raise SystemExit(f"[init] unknown skill '{skill}'")
        for src in sorted(sdir.rglob("*")):
            if src.is_file():
                for sr in skill_roots:
                    plan.append((src, f"{sr}/{skill}/{src.relative_to(sdir).as_posix()}"))
    return plan


def render(text: str, values: dict[str, str]) -> str:
    for key, val in values.items():
        text = text.replace("{{" + key + "}}", val)
    return text


def apply_opencode_denies(text: str, deny_dirs: list[str]) -> str:
    """在 permissions 数组开头插入缓存目录拦截（根目录 + 嵌套目录两条）。"""
    if not deny_dirs:
        return text
    lines = []
    for d in deny_dirs:
        lines.append(f'    {{ "action": "edit", "resource": "{d}/*", "effect": "deny" }},')
        lines.append(f'    {{ "action": "edit", "resource": "*/{d}/*", "effect": "deny" }},')
    marker = '"permissions": ['
    idx = text.find(marker)
    if idx < 0:
        raise SystemExit("[init] opencode.jsonc template has no permissions array")
    insert_at = text.find("\n", idx) + 1
    nl = "\r\n" if "\r\n" in text else "\n"
    return text[:insert_at] + nl.join(lines) + nl + text[insert_at:]


def build_ledger(args: argparse.Namespace, profile: dict[str, Any]) -> dict[str, Any]:
    ledger: dict[str, Any] = {
        "framework": "AiAgentWorkflow",
        "framework_version": framework_version(),
        "name": args.name,
        "project_id": args.id,
        "mode": args.mode,
        "stack_profile": profile.get("name", args.profile),
        "initialized_at": args.date,
    }
    for key in ("required_files", "task_board_file", "skill_md", "watch_paths", "ledger_files", "permission_fixtures"):
        if key in profile:
            ledger[key] = profile[key]
    return ledger


def init_project(args: argparse.Namespace) -> int:
    target = pathlib.Path(args.target).resolve()
    profile = load_stack_profile(args.profile)
    values = {
        "PROJECT_NAME": args.name,
        "PROJECT_ID": args.id,
        "TECH_STACK": args.stack or profile.get("tech_stack", "#待确认"),
        "DATE": args.date,
    }
    plan = plan_copies(args.codex_skill_dir, args.skill)
    ledger_rel = "workflow.profile.json"
    dests = [rel for _, rel in plan] + [ledger_rel]
    conflicts = [rel for rel in dests if (target / rel).exists()]

    if conflicts and not args.skip_existing:
        print("[init] 目标项目已存在以下文件，按约定拒绝覆盖（可先备份/合并，或使用 --skip-existing 只补缺）：")
        for rel in conflicts:
            print(f"  - {rel}")
        return 2

    written: list[str] = []
    skipped: list[str] = []
    for src, rel in plan:
        dst = target / rel
        if dst.exists():
            skipped.append(rel)
            continue
        written.append(rel)
        if args.dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in TEXT_SUFFIXES:
            text = src.read_bytes().decode("utf-8")
            text = render(text, values)
            if rel == "opencode.jsonc":
                text = apply_opencode_denies(text, list(profile.get("opencode_deny_dirs", [])))
            dst.write_bytes(text.encode("utf-8"))
        else:
            shutil.copy2(src, dst)

    if (target / ledger_rel).exists():
        skipped.append(ledger_rel)
    else:
        written.append(ledger_rel)
        if not args.dry_run:
            (target / ledger_rel).write_text(
                json.dumps(build_ledger(args, profile), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    report = {
        "target": str(target),
        "profile": profile.get("name", args.profile),
        "mode": args.mode,
        "dry_run": args.dry_run,
        "written": written,
        "skipped_existing": skipped,
        "next_steps": [
            "填写剩余 {{...}} 占位符（未知值写 #待确认）",
            f"python {FRAMEWORK_ROOT.as_posix()}/tools/verify_workflow.py --root {target.as_posix()} --profile {target.as_posix()}/workflow.profile.json",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Instantiate AiAgentWorkflow project template into a target project.")
    p.add_argument("--target", required=True, help="目标项目根目录")
    p.add_argument("--name", required=True, help="项目名称（写入 {{PROJECT_NAME}}）")
    p.add_argument("--id", default="", help="稳定小写项目 ID（默认由 --name 生成）")
    p.add_argument("--stack", default="", help="技术栈签名（默认取 profile 的 tech_stack，否则 #待确认）")
    p.add_argument("--profile", default="generic", help="framework/profiles/ 下的技术栈适配包名")
    p.add_argument("--mode", default="brownfield", choices=MODES, help="项目形态模式（见 framework/modes/）")
    p.add_argument("--skill", action="append", default=[], help="额外安装的 Skill（如 project-wiki-forge），可重复")
    p.add_argument("--codex-skill-dir", action="store_true", help="同时安装到 .agents/skills/（Codex / Gemini / Antigravity 发现位置）")
    p.add_argument("--skip-existing", action="store_true", help="已存在的文件跳过不动，只补齐缺失文件")
    p.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件")
    p.add_argument("--date", default=datetime.date.today().isoformat(), help=argparse.SUPPRESS)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.id = args.id or slugify(args.name)
    return init_project(args)


if __name__ == "__main__":
    sys.exit(main())
