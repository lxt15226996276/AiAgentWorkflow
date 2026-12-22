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
import hashlib
import json
import os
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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_reparse_or_symlink(path: pathlib.Path) -> bool:
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        return bool(attrs & 0x0400)  # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


def _has_reparse_in_relpath(root: pathlib.Path, rel: str) -> bool:
    """Check every component from root down to root/rel BEFORE resolving symlinks/junctions."""
    parts = [p for p in rel.replace("\\", "/").split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        return True
    cur = root
    for part in parts:
        cur = cur / part
        if _is_reparse_or_symlink(cur):
            return True
    return False


def _canonical_ledger_self_sha(ledger: dict[str, Any]) -> str:
    clone = {k: v for k, v in ledger.items() if k != "ledger_self_sha256"}
    raw = json.dumps(clone, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def build_ledger(
    args: argparse.Namespace,
    profile: dict[str, Any],
    managed_files: dict[str, dict[str, str]] | None = None,
    preexisting_skipped: list[str] | None = None,
) -> dict[str, Any]:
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
    if managed_files is not None:
        ledger["managed_files"] = managed_files
    if preexisting_skipped is not None:
        ledger["preexisting_skipped"] = sorted(preexisting_skipped)
    ledger["ledger_self_sha256"] = _canonical_ledger_self_sha(ledger)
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
    managed_files: dict[str, dict[str, str]] = {}
    for src, rel in plan:
        dst = target / rel
        if dst.exists():
            skipped.append(rel)
            continue
        written.append(rel)
        src_raw = src.read_bytes()
        if src.suffix.lower() in TEXT_SUFFIXES:
            text = src_raw.decode("utf-8")
            text = render(text, values)
            if rel == "opencode.jsonc":
                text = apply_opencode_denies(text, list(profile.get("opencode_deny_dirs", [])))
            out_bytes = text.encode("utf-8")
        else:
            out_bytes = src_raw
        managed_files[rel] = {
            "sha256": _sha256_bytes(out_bytes),
            "template_sha256": _sha256_bytes(src_raw),
            "origin": "created",
        }
        if args.dry_run:
            continue
        if _has_reparse_in_relpath(target, rel):
            print(json.dumps({
                "ok": False,
                "error": "REPARSE_OR_SYMLINK_WRITE_REFUSED",
                "target": str(target),
                "path": rel,
            }, ensure_ascii=False, indent=2))
            return 2
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in TEXT_SUFFIXES:
            dst.write_bytes(out_bytes)
        else:
            shutil.copy2(src, dst)

    for rel, content in extra_files.items():
        dst = target / rel
        if dst.exists():
            skipped.append(rel)
            continue
        written.append(rel)
        out_bytes = render(content, values).encode("utf-8")
        managed_files[rel] = {
            "sha256": _sha256_bytes(out_bytes),
            "template_sha256": _sha256_bytes(content.encode("utf-8")),
            "origin": "created",
        }
        if not args.dry_run:
            if _has_reparse_in_relpath(target, rel):
                print(json.dumps({
                    "ok": False,
                    "error": "REPARSE_OR_SYMLINK_WRITE_REFUSED",
                    "target": str(target),
                    "path": rel,
                }, ensure_ascii=False, indent=2))
                return 2
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(out_bytes)

    if not args.dry_run:
        for d in mode_cfg.get("extra_dirs", []):
            if _has_reparse_in_relpath(target, d):
                print(json.dumps({
                    "ok": False,
                    "error": "REPARSE_OR_SYMLINK_WRITE_REFUSED",
                    "target": str(target),
                    "path": d,
                }, ensure_ascii=False, indent=2))
                return 2
            (target / d).mkdir(parents=True, exist_ok=True)

    ledger_path = target / ledger_rel
    if ledger_path.exists():
        skipped.append(ledger_rel)
        # P1-05: Incrementally merge newly created or re-created managed files into existing ledger;
        # NEVER swallow ledger read/write failures silently.
        if not args.dry_run and managed_files:
            if _is_reparse_or_symlink(ledger_path):
                print(json.dumps({
                    "ok": False,
                    "error": "LEDGER_UPDATE_FAILED",
                    "detail": "workflow.profile.json is a symlink or reparse point",
                    "target": str(target),
                    "unregistered_written_files": sorted(managed_files.keys()),
                }, ensure_ascii=False, indent=2))
                return 2
            try:
                existing_led = json.loads(ledger_path.read_text(encoding="utf-8"))
                if not isinstance(existing_led, dict):
                    raise ValueError("workflow.profile.json root must be a JSON object")
                if "managed_files" in existing_led and not isinstance(existing_led["managed_files"], dict):
                    raise ValueError("workflow.profile.json managed_files must be a JSON object")
                old_self = str(existing_led.get("ledger_self_sha256") or "")
                was_clean = bool(old_self) and (_canonical_ledger_self_sha(existing_led) == old_self)
                existing_managed = existing_led.setdefault("managed_files", {})
                existing_skip = set(str(x) for x in (existing_led.get("preexisting_skipped") or []))
                for rel_k, rec_v in managed_files.items():
                    # Update newly created OR previously-deleted-and-recreated managed paths; never claim preexisting_skipped.
                    if rel_k not in existing_skip:
                        existing_managed[rel_k] = rec_v
                if was_clean:
                    existing_led["ledger_self_sha256"] = _canonical_ledger_self_sha(existing_led)
                ledger_path.write_text(
                    json.dumps(existing_led, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            except Exception as exc:
                print(json.dumps({
                    "ok": False,
                    "error": "LEDGER_UPDATE_FAILED",
                    "detail": f"{type(exc).__name__}: {exc}",
                    "target": str(target),
                    "unregistered_written_files": sorted(managed_files.keys()),
                }, ensure_ascii=False, indent=2))
                return 2
    else:
        written.append(ledger_rel)
        if not args.dry_run:
            if _has_reparse_in_relpath(target, ledger_rel):
                print(json.dumps({
                    "ok": False,
                    "error": "REPARSE_OR_SYMLINK_WRITE_REFUSED",
                    "target": str(target),
                    "path": ledger_rel,
                }, ensure_ascii=False, indent=2))
                return 2
            try:
                ledger_path.write_text(
                    json.dumps(
                        build_ledger(args, profile, managed_files=managed_files, preexisting_skipped=skipped),
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            except Exception as exc:
                print(json.dumps({
                    "ok": False,
                    "error": "LEDGER_WRITE_FAILED",
                    "detail": f"{type(exc).__name__}: {exc}",
                    "target": str(target),
                    "unregistered_written_files": sorted(managed_files.keys()),
                }, ensure_ascii=False, indent=2))
                return 2

    report = {
        "target": str(target),
        "profile": profile.get("name", args.profile),
        "mode": args.mode,
        "skill_roots": skill_roots,
        "dry_run": args.dry_run,
        "written": written,
        "skipped_existing": skipped,
        "managed_file_count": len(managed_files),
        "next_steps": [
            "核对 AGENTS.md 与 project-conventions.md 中标为 #待确认 的工程事实",
            f"python {FRAMEWORK_ROOT.as_posix()}/tools/verify_workflow.py --root {target.as_posix()} --profile {target.as_posix()}/workflow.profile.json",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def eject_project(args: argparse.Namespace) -> int:
    """按 workflow.profile.json 的所有权与哈希记录安全拔桩：仅移除未改动的框架新建文件，绝不误删业务与人工改动文件。"""
    target = pathlib.Path(args.target).resolve()
    ledger_path = target / "workflow.profile.json"
    if not ledger_path.is_file():
        print(json.dumps({"ok": False, "error": "MISSING_WORKFLOW_PROFILE_LEDGER", "target": str(target)}, ensure_ascii=False, indent=2))
        return 2
    try:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"INVALID_LEDGER_JSON: {exc}", "target": str(target)}, ensure_ascii=False, indent=2))
        return 2
    managed = ledger.get("managed_files")
    if not isinstance(managed, dict) or not managed:
        print(json.dumps({"ok": False, "error": "LEGACY_LEDGER_NO_OWNERSHIP_MANIFEST", "target": str(target)}, ensure_ascii=False, indent=2))
        return 2

    apply_mode = bool(args.apply) and not bool(args.dry_run)
    removable_unmodified: list[str] = []
    preserve_locally_modified: list[str] = []
    already_missing: list[str] = []
    preserve_preexisting = sorted(str(x) for x in (ledger.get("preexisting_skipped") or []))

    for rel, rec in sorted(managed.items()):
        if not isinstance(rec, dict):
            continue
        raw_p = target / rel
        if _has_reparse_in_relpath(target, rel):
            preserve_locally_modified.append(rel)
            continue
        if not raw_p.exists():
            already_missing.append(rel)
            continue
        p = raw_p.resolve()
        try:
            p.relative_to(target)
        except ValueError:
            preserve_locally_modified.append(rel)
            continue
        if not raw_p.is_file() or not os.path.samefile(raw_p, p):
            preserve_locally_modified.append(rel)
            continue
        cur_sha = _sha256_bytes(raw_p.read_bytes())
        if cur_sha == str(rec.get("sha256") or ""):
            removable_unmodified.append(rel)
        else:
            preserve_locally_modified.append(rel)

    # P0-02: Protect workflow.profile.json itself if the user customized any ledger field after installation.
    rec_self_sha = str(ledger.get("ledger_self_sha256") or "")
    ledger_is_unmodified = bool(rec_self_sha) and (_canonical_ledger_self_sha(ledger) == rec_self_sha) and (not _is_reparse_or_symlink(ledger_path))
    if not ledger_is_unmodified:
        preserve_locally_modified.append("workflow.profile.json")

    removed: list[str] = []
    removed_ledger = False
    if apply_mode:
        prunable_dirs: set[pathlib.Path] = set()
        for rel in removable_unmodified:
            raw_fp = target / rel
            if _has_reparse_in_relpath(target, rel) or not raw_fp.is_file():
                continue
            expected_sha = str((managed.get(rel) or {}).get("sha256") or "")
            if _sha256_bytes(raw_fp.read_bytes()) != expected_sha:
                continue
            raw_fp.unlink()
            removed.append(rel)
            cur_d = raw_fp.parent
            while cur_d != target and target in cur_d.parents:
                prunable_dirs.add(cur_d)
                cur_d = cur_d.parent
        for d in sorted(prunable_dirs, key=lambda x: len(x.parts), reverse=True):
            try:
                if d.is_dir() and not _is_reparse_or_symlink(d) and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass
        if not preserve_locally_modified and ledger_is_unmodified:
            ledger_path.unlink()
            removed_ledger = True
        elif ledger_is_unmodified:
            remaining = {k: v for k, v in managed.items() if k in set(preserve_locally_modified)}
            ledger["managed_files"] = remaining
            ledger["ejected_unmodified_count"] = len(removed)
            ledger["ledger_self_sha256"] = _canonical_ledger_self_sha(ledger)
            ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = {
        "ok": True,
        "action": "eject",
        "target": str(target),
        "dry_run": not apply_mode,
        "removable_unmodified": removable_unmodified,
        "removed": removed,
        "removed_ledger": removed_ledger,
        "preserve_locally_modified": preserve_locally_modified,
        "preserve_preexisting": preserve_preexisting,
        "already_missing": already_missing,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Instantiate AiAgentWorkflow project template into a target project.")
    p.add_argument("--target", required=True, help="目标项目根目录")
    p.add_argument("--name", default="", help="项目名称（写入 {{PROJECT_NAME}}；--eject 时可省略）")
    p.add_argument("--id", default="", help="稳定小写项目 ID（默认由 --name 生成）")
    p.add_argument("--stack", default="", help="技术栈签名（默认取 profile 的 tech_stack，否则 #待确认）")
    p.add_argument("--profile", default="generic", help="framework/profiles/ 下的技术栈适配包名")
    p.add_argument("--mode", default="brownfield", choices=MODES, help="项目形态模式（见 framework/modes/）")
    p.add_argument("--skill", action="append", default=[], help="额外安装的 Skill（如 project-wiki-forge），可重复")
    p.add_argument("--codex-skill-dir", action="store_true", help="同时安装到 .agents/skills/（Codex / Gemini / Antigravity 发现位置）")
    p.add_argument("--all-client-skills", action="store_true", help="同时安装到 .opencode/skills、.agents/skills、.cursor/skills、.claude/skills")
    p.add_argument("--skill-dir", action="append", default=[], help="自定义额外 Skill 安装目录（可重复）")
    p.add_argument("--skip-existing", action="store_true", help="已存在的文件跳过不动，只补齐缺失文件")
    p.add_argument("--eject", action="store_true", help="按 workflow.profile.json 所有权清单安全拔桩（默认只预演，需配 --apply 才删除未改动框架文件）")
    p.add_argument("--apply", action="store_true", help="配合 --eject 执行实际移除（仅删除哈希未变的框架文件）")
    p.add_argument("--dry-run", action="store_true", help="只打印计划，不写/不删文件")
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
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.eject:
        return eject_project(args)
    if not args.name.strip():
        parser.error("the following arguments are required: --name (unless --eject is specified)")
    args.id = args.id or slugify(args.name)
    return init_project(args)


if __name__ == "__main__":
    sys.exit(main())
