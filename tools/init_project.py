#!/usr/bin/env python3
"""AiAgentWorkflow 项目初始化器：把 `framework/project-template/` 按 Mode × Profile 实例化到目标项目。

设计约束：
- 默认**绝不覆盖**目标项目已有文件：发现冲突即列清单并以退出码 2 停止；
  `--skip-existing` 只补齐缺失文件；不提供静默覆盖选项。
- 读取 `framework/modes/manifests.json` 按 `--mode` 实际实例化专属目录、文件与推荐约束包；
- 渲染核心占位符并将未指定的可选占位符填充为 `#待确认`（零原始 `{{...}}` 残留）；
- 读取 `framework/profiles/<name>/profile.json`：`opencode_deny_dirs` 写入 opencode.jsonc 护栏，
  `required_files` / `watch_paths` / `ledger_files` 写入目标项目的 `workflow.profile.json` 接入账本；
- 支持按需将 Skill 安装到 `.opencode/skills`、`.agents/skills`、`.cursor/skills`、`.claude/skills`。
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
MODES_MANIFEST = FRAMEWORK_ROOT / "framework" / "modes" / "manifests.json"
CONSTRAINTS_DIR = FRAMEWORK_ROOT / "framework" / "constraints"
MODES = ("learning", "prototype", "replicate", "brownfield")
CORE_SKILL = "agent-workflow"
TEXT_SUFFIXES = {".md", ".mdc", ".json", ".jsonc", ".txt", ""}
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")


def framework_version() -> str:
    vf = FRAMEWORK_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def load_stack_profile(name: str) -> dict[str, Any]:
    path = PROFILES_DIR / name / "profile.json"
    if not path.exists():
        available = sorted(p.parent.name for p in PROFILES_DIR.glob("*/profile.json"))
        raise SystemExit(f"[init] unknown profile '{name}', available: {available}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_mode_manifest(mode: str) -> dict[str, Any]:
    if not MODES_MANIFEST.exists():
        return {"label": mode, "summary": "#待确认", "extra_dirs": [], "extra_files": {}, "recommended_constraints": []}
    data = json.loads(MODES_MANIFEST.read_text(encoding="utf-8"))
    return dict(data.get(mode, {}))


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def resolve_skill_roots(args: argparse.Namespace) -> list[str]:
    roots = [".opencode/skills"]
    if args.codex_skill_dir:
        roots.append(".agents/skills")
    if args.all_client_skills:
        roots.extend([".agents/skills", ".cursor/skills", ".claude/skills"])
    for extra in args.skill_dir:
        norm = extra.strip().strip("/\\").replace("\\", "/")
        if norm:
            roots.append(norm)
    deduped: list[str] = []
    for r in roots:
        if r not in deduped:
            deduped.append(r)
    return deduped


def plan_copies(
    skill_roots: list[str],
    extra_skills: list[str],
    mode_cfg: dict[str, Any],
) -> list[tuple[pathlib.Path, str]]:
    """返回 (源文件, 目标相对路径) 列表。"""
    plan: list[tuple[pathlib.Path, str]] = []
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        if src.is_file():
            plan.append((src, src.relative_to(TEMPLATE_DIR).as_posix()))
    for skill in [CORE_SKILL, *extra_skills]:
        sdir = SKILLS_DIR / skill
        if not sdir.is_dir():
            raise SystemExit(f"[init] unknown skill '{skill}'")
        for src in sorted(sdir.rglob("*")):
            if src.is_file():
                for sr in skill_roots:
                    plan.append((src, f"{sr}/{skill}/{src.relative_to(sdir).as_posix()}"))
    for cname in mode_cfg.get("recommended_constraints", []):
        cfile = CONSTRAINTS_DIR / f"{cname}.md"
        if not cfile.is_file():
            raise SystemExit(
                f"[init] missing recommended constraint file '{cfile.name}' referenced by mode '{mode_cfg.get('label', '')}'"
            )
        plan.append((cfile, f"Docs/Architecture/constraints/{cname}.md"))
    return plan


def render(text: str, values: dict[str, str], fill_remaining: bool = True) -> str:
    for key, val in values.items():
        text = text.replace("{{" + key + "}}", val)
    if fill_remaining:
        text = PLACEHOLDER_RE.sub("#待确认", text)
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
    mode_cfg = load_mode_manifest(args.mode)
    values = {
        "PROJECT_NAME": args.name,
        "PROJECT_ID": args.id,
        "TECH_STACK": args.stack or profile.get("tech_stack", "#待确认"),
        "DATE": args.date,
        "MODE": args.mode,
        "MODE_SUMMARY": mode_cfg.get("summary", "#待确认"),
        "AGENT_NAME": "init-bootstrap",
        "STATE_WRITTEN": "是",
        "STATE_VERIFIED": "待跑 verify_workflow.py",
        "STATE_E2E": "未验证",
        "STATE_SIGNED": "待用户签收",
        "USER_SIGNOFF": "待签收",
        "LOCK_STATUS": "无",
    }
    skill_roots = resolve_skill_roots(args)
    plan = plan_copies(skill_roots, args.skill, mode_cfg)
    extra_files: dict[str, str] = dict(mode_cfg.get("extra_files", {}))
    ledger_rel = "workflow.profile.json"
    dests = [rel for _, rel in plan] + list(extra_files.keys()) + [ledger_rel]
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

    for rel, content in extra_files.items():
        dst = target / rel
        if dst.exists():
            skipped.append(rel)
            continue
        written.append(rel)
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(render(content, values).encode("utf-8"))

    if not args.dry_run:
        for d in mode_cfg.get("extra_dirs", []):
            (target / d).mkdir(parents=True, exist_ok=True)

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
        "skill_roots": skill_roots,
        "dry_run": args.dry_run,
        "written": written,
        "skipped_existing": skipped,
        "next_steps": [
            "核对 AGENTS.md 与 project-conventions.md 中标为 #待确认 的工程事实",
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
    p.add_argument("--all-client-skills", action="store_true", help="同时安装到 .opencode/skills、.agents/skills、.cursor/skills、.claude/skills")
    p.add_argument("--skill-dir", action="append", default=[], help="自定义额外 Skill 安装目录（可重复）")
    p.add_argument("--skip-existing", action="store_true", help="已存在的文件跳过不动，只补齐缺失文件")
    p.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件")
    p.add_argument("--date", default=datetime.date.today().isoformat(), help=argparse.SUPPRESS)
    return p


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    args.id = args.id or slugify(args.name)
    return init_project(args)


if __name__ == "__main__":
    sys.exit(main())
