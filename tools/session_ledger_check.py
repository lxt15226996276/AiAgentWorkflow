#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用会话防漏档检查器（客户端无关：Antigravity / Codex / Claude Code / ZCode 共用）。

用法：
  python tools/session_ledger_check.py --root <PROJECT_ROOT> --end
  python tools/session_ledger_check.py --root <PROJECT_ROOT> --start
  python tools/session_ledger_check.py --root <PROJECT_ROOT> --start --codex-json=SessionStart
  python tools/session_ledger_check.py --root <PROJECT_ROOT> --end --codex-json=SessionEnd
  python tools/session_ledger_check.py --root <PROJECT_ROOT> --start --zcode-json

原理：
  读取目标项目根目录的 `workflow.profile.json`（若存在）中的 `watch_paths` 与 `ledger_files`，
  比较代码/文档最新修改时间（mtime）与台账（如 `Docs/Current/session-active.md`）最新 mtime。
  先核交接结构，再检查时间。默认只读；仅显式 --write-marker 写入或清理待补档标记。
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import stat
import sys
from typing import Any

DEFAULT_WATCH = [
    "src",
    "Assets/Scripts",
    "js",
    "h5",
    "Docs/Plans",
    "Docs/Research",
    "Docs/IterationLogs",
]

DEFAULT_LEDGERS = [
    "Docs/Current/session-active.md",
    "Docs/Current/task-board.md",
]

MARKER_REL = "Docs/Current/.ledger-pending.md"
HANDOFF_REL = "Docs/Current/session-active.md"
RESUME_MARK = "<!-- aaw:resume -->"


def inspect_handoff(text: str) -> tuple[bool, str]:
    """Check structure only. Never return user text, links or commands to a hook."""
    text = text.lstrip("\ufeff")
    visible = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if not any(s.strip() and not re.match(r"^\s*#{1,6}(?:\s|$)", s) for s in visible.splitlines()):
        return False, "交接页空白或仅有标题，请核原始需求再接续。"
    markers = [i for i, s in enumerate(text.splitlines()) if s.strip() == RESUME_MARK]
    if not markers:
        return False, ""  # legacy free-form handoff
    if len(markers) != 1:
        return True, "交接标记重复，请保留当前一份。"
    section = "\n".join(text.splitlines()[markers[0] + 1:])
    section = re.split(r"^#{1,6}\s", section, maxsplit=1, flags=re.M)[0]
    section = re.sub(r"<!--.*?-->", "", section, flags=re.S)
    for key in ("初心", "演变", "实践"):
        fields = re.findall(rf"^- {key}[：:](.*)$", section, flags=re.M)
        if len(fields) != 1 or not fields[0].strip():
            return True, f"交接项「{key}」需在标记后单列一行且非空。"
    return True, ""


def load_config(root: pathlib.Path) -> tuple[list[str], list[str]]:
    profile_path = root / "workflow.profile.json"
    if profile_path.exists():
        try:
            data: dict[str, Any] = json.loads(profile_path.read_text(encoding="utf-8"))
            watch = data.get("watch_paths") or DEFAULT_WATCH
            ledgers = data.get("ledger_files") or DEFAULT_LEDGERS
            return list(watch), list(ledgers)
        except Exception:
            pass
    return list(DEFAULT_WATCH), list(DEFAULT_LEDGERS)


def newest_mtime(root: pathlib.Path, rel_paths: list[str], ignore_rels: set[str], top_n: int = 5) -> tuple[float, list[tuple[float, str]]]:
    newest = 0.0
    hits: list[tuple[float, str]] = []
    for rel in rel_paths:
        p = root / rel
        if not p.exists():
            continue
        if p.is_file():
            norm = str(p.relative_to(root)).replace("\\", "/")
            if norm in ignore_rels:
                continue
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > newest:
                newest = m
            hits.append((m, norm))
        elif p.is_dir():
            for f in p.rglob("*"):
                if not f.is_file():
                    continue
                if any(part.startswith(".") for part in f.relative_to(root).parts):
                    continue
                norm = str(f.relative_to(root)).replace("\\", "/")
                if norm in ignore_rels:
                    continue
                try:
                    m = f.stat().st_mtime
                except OSError:
                    continue
                if m > newest:
                    newest = m
                hits.append((m, norm))
    hits.sort(reverse=True)
    return newest, hits[:top_n]


def fmt_ts(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def run_check(root: pathlib.Path, mode: str, write_marker: bool = False) -> tuple[int, list[str]]:
    path = root / HANDOFF_REL
    active = False
    try:
        current = root
        for part in pathlib.PurePosixPath(HANDOFF_REL).parts:
            current /= part
            if current.is_symlink() or (current.exists() and
                    getattr(current.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                return 2, ["[session-ledger] 交接路径含链接或重解析点，请核实项目边界。"]
        if path.exists():
            if not path.is_file():
                return 2, ["[session-ledger] 交接页不是常规文件。"]
            active, error = inspect_handoff(path.read_text(encoding="utf-8-sig"))
            if error:
                return 2, ["[session-ledger] " + error]
    except (OSError, UnicodeError):
        return 2, ["[session-ledger] 无法读取 UTF-8 交接页，请核实文件。"]
    code, lines = _check_freshness(root, mode, write_marker)
    if active and mode == "start":
        lines.append(f"[session-ledger] 请读 {HANDOFF_REL} 的「下一班第一步」。"
                     "行动前回查原始要求、每次重要取舍的理由和有效版本，核对例外范围与未决项。"
                     "区分用户决定、助手建议和未验证结果。交付前核对旧版保留项与新增要求。")
    return code, lines


def _check_freshness(root: pathlib.Path, mode: str, write_marker: bool) -> tuple[int, list[str]]:
    watch_paths, ledger_files = load_config(root)
    marker = root / MARKER_REL
    ledger_set = {x.replace("\\", "/") for x in ledger_files}
    ledger_set.add(MARKER_REL)

    lines: list[str] = []
    primary_ledger = root / HANDOFF_REL
    existing_ledgers = [root / x for x in ledger_files if (root / x).exists()]
    if primary_ledger.exists():
        # 主台账 session-active.md 必须跟进，不能仅靠改动 task-board.md 掩盖漏写交接
        ledger_mtime = primary_ledger.stat().st_mtime
    else:
        ledger_mtime = max((p.stat().st_mtime for p in existing_ledgers), default=0.0)
    work_mtime, top_hits = newest_mtime(root, watch_paths, ignore_rels=ledger_set)

    if mode == "start":
        if marker.exists():
            if ledger_mtime > marker.stat().st_mtime:
                if write_marker:
                    marker.unlink(missing_ok=True)
                    lines.append("[session-ledger] 已检测到台账已补写，自动清除待补档标记。")
                else:
                    lines.append("[session-ledger] 已检测到台账已补写（只读模式，未删除待补档标记；加 --write-marker 可自动清除）。")
                return 0, lines
            lines.append("[session-ledger] 拦截提醒：上一班存在未回写台账记录，请先核对并更新 Docs/Current/session-active.md。")
            lines.append(marker.read_text(encoding="utf-8").strip())
            return 2, lines
        if work_mtime > ledger_mtime and ledger_mtime > 0:
            lines.append(f"[session-ledger] 提醒：工程最新改动({fmt_ts(work_mtime)})晚于台账({fmt_ts(ledger_mtime)})，开场请先核对进度是否漂移。")
            return 0, lines
        return 0, lines

    # mode == "end"
    if work_mtime > ledger_mtime + 2.0:
        if write_marker:
            marker.parent.mkdir(parents=True, exist_ok=True)
            body = [
                "# 待补档标记（session-ledger-check 自动生成）",
                "",
                f"- 检测时间：{fmt_ts(datetime.datetime.now().timestamp())}",
                f"- 工程最新改动：{fmt_ts(work_mtime)}",
                f"- 台账最新更新：{fmt_ts(ledger_mtime) if ledger_mtime else '无台账文件'}",
                "- 最近改动文件：",
            ]
            for ts, rel in top_hits:
                body.append(f"  - `{rel}` ({fmt_ts(ts)})")
            marker.write_text("\n".join(body) + "\n", encoding="utf-8")
            lines.append(f"[session-ledger] 警告：工程改动晚于台账更新，已写入 {MARKER_REL}。请在交班前更新台账。")
        else:
            lines.append(f"[session-ledger] 警告（只读模式）：工程改动({fmt_ts(work_mtime)})晚于台账({fmt_ts(ledger_mtime) if ledger_mtime else '无台账文件'})，未落盘标记；加 --write-marker 可写 {MARKER_REL}。")
        return 2, lines

    if marker.exists() and write_marker:
        marker.unlink(missing_ok=True)
    lines.append("[session-ledger] OK：台账更新不早于工程改动。")
    return 0, lines


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="AiAgentWorkflow 会话防漏档检查器")
    parser.add_argument("--root", default=".", help="目标项目根目录")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--start", action="store_true", help="会话开场检查")
    group.add_argument("--end", action="store_true", help="会话收尾检查")
    parser.add_argument("--write-marker", action="store_true", help="显式允许写入或清理 Docs/Current/.ledger-pending.md（默认严格只读）")
    parser.add_argument("--codex-json", default="", help="Codex hook 输出模式（SessionStart / SessionEnd）")
    parser.add_argument("--zcode-json", action="store_true", help="ZCode hook JSON 输出模式")
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    mode = "start" if args.start else "end"
    code, lines = run_check(root, mode, write_marker=bool(args.write_marker))

    if args.zcode_json:
        if lines:
            print(json.dumps({"additionalContext": "\n".join(lines)}, ensure_ascii=False))
        return code

    if args.codex_json:
        if args.codex_json == "SessionStart" and lines:
            print(
                json.dumps(
                    {
                        "hookSpecificOutput": {
                            "hookEventName": "SessionStart",
                            "additionalContext": "\n".join(lines),
                        }
                    },
                    ensure_ascii=False,
                )
            )
        return code

    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
