#!/usr/bin/env python3
"""AiAgentWorkflow 通用工作流机器门禁脚本。

检查项（只声明自己真正能检查的内容）：
1. 必需工作流文件存在性（支持通过 `--profile` 注入特定技术栈的文件列表）；
2. Markdown 内部相对链接 0 断链（含本地 `SKILL.md`）；
3. `AGENTS.md §x(.y)?` 章节语义引用存在性；
4. `opencode.jsonc` 解析与基于 OpenCode v2.4.2 路径子集的正则护栏回归；
5. 任务清单中引用的 `Docs/Current/evidence/...` 存在且 JSON 结果通过结构与 `exit_code == 0` 校验；
6. `--check-templates`：检查框架自身的 `framework/` 与 `packages/` 无业务/个人路径泄漏，
   且 `framework/project-template/opencode.jsonc` 可解析；
7. `--selftest`：在隔离副本上对 `tests/fixtures/pass-minimal` 与 `framework/` 做故障注入反证，验证检查器必须报红，
   并用 `tools/init_project.py` 真实走一遍初始化流程。
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import io
import json
import os
import pathlib
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from typing import Any


DEFAULT_PROFILE: dict[str, Any] = {
    "name": "generic",
    "required_files": [
        "AGENTS.md",
        "CLAUDE.md",
        "GEMINI.md",
        ".cursorrules",
        ".rules",
        ".cursor/rules/000-global-constraints.mdc",
        ".github/copilot-instructions.md",
        "opencode.jsonc",
        ".opencode/skills/agent-workflow/SKILL.md",
        ".opencode/skills/agent-workflow/NOTICE",
        "Docs/README.md",
        "Docs/Architecture/00-workflow-system.md",
        "Docs/Architecture/project-conventions.md",
        "Docs/Current/project-fingerprint.md",
        "Docs/Current/session-active.md",
        "Docs/Current/task-board.md",
        "Docs/Current/pitfall-log.md",
        "Docs/Current/evidence/README.md",
    ],
    "task_board_file": "Docs/Current/task-board.md",
    "skill_md": ".opencode/skills/agent-workflow/SKILL.md",
    "pitfall_schema_since": "2026-12-22",
    "watch_paths": [
        "src",
        "Docs/Plans",
        "Docs/Research",
        "Docs/IterationLogs",
    ],
    "ledger_files": [
        "Docs/Current/session-active.md",
        "Docs/Current/task-board.md",
    ],
    "review_doc_exclude_after_marker": {},
    "permission_fixtures": [
        ["edit", ".git/config", "deny"],
        ["edit", "nested/.git/config", "deny"],
        ["edit", "dist/app.js", "deny"],
        ["edit", "build/out.bin", "deny"],
        ["edit", "Docs/Current/session-active.md", None],
        ["shell", "git clean -fd", "deny"],
        ["shell", "git push", "ask"],
        ["shell", "git push origin main", "ask"],
        ["shell", "git reset --hard", "ask"],
        ["shell", "git checkout -- .", "ask"],
    ],
}

# 内置仅保留零私密通用结构模式（个人绝对路径 / 令牌）；私有项目禁用词一律外置到 gitignored
# `local/forbidden-terms.local.txt` 或经 `--forbidden-terms-file` / `AAW_FORBIDDEN_TERMS_FILE` 注入。
_WIN_USER_PATH_RE = r"[A-Za-z]:" + r"[\\/]+" + "Users" + r"[\\/]"
_NIX_USER_PATH_RE = r"/(?:Users|home)/[A-Za-z0-9._-]+/"
_SECRET_TOKEN_RE = (
    r"(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}"
    r"|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"
)
BUILTIN_LEAK_RE = re.compile(f"{_WIN_USER_PATH_RE}|{_NIX_USER_PATH_RE}|{_SECRET_TOKEN_RE}")
FORBIDDEN_TEMPLATE_TERMS: list[str] = []
LOCAL_FORBIDDEN_TERMS_REL = "local/forbidden-terms.local.txt"


def load_forbidden_terms(framework_root: pathlib.Path, extra_file: str = "", extra_terms: list[str] | None = None) -> list[str]:
    terms: list[str] = list(FORBIDDEN_TEMPLATE_TERMS)
    candidates: list[pathlib.Path] = []
    if extra_file:
        candidates.append(pathlib.Path(extra_file).expanduser().resolve())
    env_file = os.environ.get("AAW_FORBIDDEN_TERMS_FILE", "").strip()
    if env_file:
        candidates.append(pathlib.Path(env_file).expanduser().resolve())
    default_local = framework_root / LOCAL_FORBIDDEN_TERMS_REL
    if default_local.is_file():
        candidates.append(default_local)
    for fp in candidates:
        if not fp.is_file():
            raise FileNotFoundError(f"forbidden terms file not found: {fp}")
        for raw_line in fp.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#"):
                terms.append(line)
    if extra_terms:
        terms.extend(t.strip() for t in extra_terms if t and t.strip())
    deduped: list[str] = []
    seen: set[str] = set()
    for t in terms:
        low = t.lower()
        if low not in seen:
            seen.add(low)
            deduped.append(t)
    return deduped


def strip_jsonc_comments(text: str) -> str:
    """移除 // 行注释（保留字符串内的 //）。"""
    out: list[str] = []
    in_str = False
    escape = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            i += 1
        else:
            if ch == '"':
                in_str = True
                out.append(ch)
                i += 1
            elif ch == "/" and i + 1 < n and text[i + 1] == "/":
                while i < n and text[i] != "\n":
                    i += 1
            else:
                out.append(ch)
                i += 1
    return "".join(out)


def opencode_v2_wildcard_match(pattern: str, value: str, ignore_case: bool = False) -> bool:
    """OpenCode v2.4.2 `wildcard.ts` 的 Python 路径子集回归近似。"""
    normalized = value.replace("\\", "/")
    escaped = re.sub(r"([.+^${}()|\[\]\\])", r"\\\1", pattern.replace("\\", "/"))
    escaped = escaped.replace("*", ".*").replace("?", ".")
    if escaped.endswith(" .*"):
        escaped = escaped[:-3] + "( .*)?"
    flags = re.S | (re.I if (sys.platform == "win32" or ignore_case) else 0)
    return re.fullmatch(escaped, normalized, flags=flags) is not None


def eval_permission(perms: list[dict[str, Any]], action: str, resource: str, ignore_case: bool = False) -> str | None:
    result: str | None = None
    for rule in perms:
        if rule.get("action") == action and opencode_v2_wildcard_match(str(rule.get("resource", "")), resource, ignore_case=ignore_case):
            result = rule.get("effect")
    return result


def extract_agents_sections(agents_text: str) -> set[str]:
    sections: set[str] = set()
    for line in agents_text.splitlines():
        m = re.match(r"^#{2,4}\s+(\d+(?:\.\d+)?)\b", line.strip())
        if m:
            sections.add(m.group(1))
    return sections


def _is_strict_int(val: Any) -> bool:
    """严格整数判断：拒绝 bool（True/False 是 int 子类）与 float（0.0 == 0）。"""
    return type(val) is int


def validate_evidence_json(path: pathlib.Path, require_coverage: bool = True) -> list[str]:
    issues: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{path.name}: invalid JSON ({exc})"]
    if not isinstance(data, dict) or not data:
        return [f"{path.name}: empty or non-object JSON"]

    for key in ("task_id", "timestamp", "evidence_level", "exit_code", "commands"):
        if key not in data:
            issues.append(f"{path.name}: missing required key '{key}'")
    for sk in ("task_id", "timestamp", "evidence_level"):
        if sk in data and (not isinstance(data.get(sk), str) or not data[sk].strip()):
            issues.append(f"{path.name}: '{sk}' must be a non-empty string, got {data.get(sk)!r}")
    top_ec = data.get("exit_code")
    if not _is_strict_int(top_ec) or top_ec != 0:
        issues.append(f"{path.name}: exit_code must be strict int 0, got {top_ec!r} ({type(top_ec).__name__})")
    if "repository_gate" in data:
        rg = data.get("repository_gate")
        if not isinstance(rg, dict) or not _is_strict_int(rg.get("exit_code")) or rg.get("exit_code") != 0:
            issues.append(f"{path.name}: repository_gate.exit_code must be strict int 0, got {rg!r}")
    if "acceptance_complete" in data and data.get("acceptance_complete") is not True:
        issues.append(f"{path.name}: acceptance_complete must be true when present, got {data.get('acceptance_complete')!r}")
    cmds = data.get("commands")
    if not isinstance(cmds, list) or not cmds:
        issues.append(f"{path.name}: 'commands' must be a non-empty list")
    else:
        for idx, item in enumerate(cmds):
            if not isinstance(item, dict):
                issues.append(f"{path.name}: commands[{idx}] must be object")
                continue
            for ck in ("command", "cwd", "exit_code"):
                if ck not in item:
                    issues.append(f"{path.name}: commands[{idx}] missing '{ck}'")
            if "command" in item and (not isinstance(item.get("command"), str) or not item["command"].strip()):
                issues.append(f"{path.name}: commands[{idx}].command must be non-empty string")
            if "cwd" in item and (not isinstance(item.get("cwd"), str) or not item["cwd"].strip()):
                issues.append(f"{path.name}: commands[{idx}].cwd must be non-empty string")
            cec = item.get("exit_code")
            if not _is_strict_int(cec) or cec != 0:
                issues.append(f"{path.name}: commands[{idx}].exit_code must be strict int 0, got {cec!r} ({type(cec).__name__})")

    if require_coverage or "coverage" in data:
        cov = data.get("coverage")
        if not isinstance(cov, dict):
            issues.append(f"{path.name}: 'coverage' must be an object with executed/compared >= 1")
        else:
            for ck in ("executed", "compared"):
                val = cov.get(ck)
                if not _is_strict_int(val) or val < 1:
                    issues.append(f"{path.name}: coverage.{ck} must be strict int >= 1, got {val!r}")
            if "skipped" in cov and not isinstance(cov.get("skipped"), list):
                issues.append(f"{path.name}: coverage.skipped must be a list")
            sk_req = cov.get("skipped_required", [])
            if not isinstance(sk_req, list) or sk_req:
                issues.append(f"{path.name}: coverage.skipped_required must be empty list, got {sk_req!r}")
    return issues


def check_task_board_dag(task_file: pathlib.Path) -> dict[str, Any]:
    """解析 task-board.md 中的 YAML 任务卡，校验任务 ID 唯一性、depends_on 存在性与无环（DAG）。"""
    if not task_file.exists():
        return {"tasks": 0, "duplicate_ids": [], "missing_deps": [], "cycles": []}
    text = task_file.read_text(encoding="utf-8")
    graph: dict[str, list[str]] = {}
    duplicate_ids: list[str] = []

    for m in re.finditer(r"```ya?ml\s*\n(.*?)```", text, re.S):
        block = m.group(1)
        task_id = ""
        deps: list[str] = []
        in_deps = False
        for raw_line in block.splitlines():
            line = raw_line.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if not line.startswith((" ", "\t")):
                in_deps = False
                m_id = re.match(r"^id\s*:\s*(.+)$", line)
                if m_id:
                    task_id = m_id.group(1).strip().strip("\"'")
                    continue
                m_dep = re.match(r"^depends_on\s*:\s*(.*)$", line)
                if m_dep:
                    val = m_dep.group(1).strip()
                    if val.startswith("[") and val.endswith("]"):
                        inner = val[1:-1].strip()
                        if inner:
                            deps.extend(x.strip().strip("\"'") for x in inner.split(",") if x.strip())
                    elif not val:
                        in_deps = True
            elif in_deps:
                m_item = re.match(r"^\s*-\s*(.+)$", line)
                if m_item:
                    deps.append(m_item.group(1).strip().strip("\"'"))
        if not task_id or any(tok in task_id for tok in ("YYYY", "<", "{{")):
            continue
        if task_id in graph:
            duplicate_ids.append(task_id)
        graph[task_id] = [d for d in deps if d and not any(tok in d for tok in ("YYYY", "<", "{{"))]

    missing_deps = [
        {"task": tid, "missing_dep": dep}
        for tid, deps in graph.items()
        for dep in deps
        if dep not in graph
    ]

    # 3-color DFS cycle detection (0=unvisited, 1=visiting, 2=done)
    state: dict[str, int] = {tid: 0 for tid in graph}
    cycles: list[list[str]] = []
    stack: list[str] = []

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in graph.get(node, []):
            if dep not in state:
                continue
            if state[dep] == 1:
                idx = stack.index(dep)
                cycles.append(stack[idx:] + [dep])
            elif state[dep] == 0:
                dfs(dep)
        stack.pop()
        state[node] = 2

    for tid in graph:
        if state[tid] == 0:
            dfs(tid)

    return {
        "tasks": len(graph),
        "duplicate_ids": duplicate_ids,
        "missing_deps": missing_deps,
        "cycles": cycles,
    }


def load_profile(profile_path: str) -> dict[str, Any]:
    if not profile_path:
        return dict(DEFAULT_PROFILE)
    p = pathlib.Path(profile_path).resolve()
    data = json.loads(p.read_text(encoding="utf-8"))
    merged = dict(DEFAULT_PROFILE)
    merged.update(data)
    return merged


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def git_status_dirty(root: pathlib.Path) -> bool:
    if not (root / ".git").exists():
        return False
    try:
        out = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1"], text=True).strip()
        return bool(out)
    except Exception:
        return True


def git_head_sha(root: pathlib.Path) -> str:
    if not (root / ".git").exists():
        return "not-a-git-repo"
    try:
        return subprocess.check_output(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def _resolve_under_root(root: pathlib.Path, rel_or_abs: str) -> pathlib.Path | None:
    """用真实路径解析比对（不做 .strip() 抹空格或 .lstrip('./') 抹点前缀），彻底杜绝字符级路径伪装。"""
    if not rel_or_abs:
        return None
    p = pathlib.Path(rel_or_abs)
    resolved = (p if p.is_absolute() else (root / p)).resolve()
    try:
        resolved.relative_to(root.resolve())
        return resolved
    except ValueError:
        return None


VALID_OBSTACLE_TYPES = frozenset({
    "hard_boundary",
    "tool_debt",
    "core_blocker",
    "local_workaround",
    "spec_contradiction",
})
VALID_METHODOLOGY_ACTIONS = frozenset({"keep", "tighten", "fix_tool", "retire"})
_PITFALL_HEADING_RE = re.compile(
    r"^##\s+(K-(\d{4})-(\d{2})-(\d{2})(?:-[A-Za-z0-9-]+)?|K-(\d{4})-(\d{2})-\d{3,}|K-(\d{2})(\d{2})-[A-Za-z0-9-]+|坑(\d{4})(\d{2})(\d{2})-\d{2})\b"
)
_PITFALL_FILE_YM_RE = re.compile(r"(20\d{2})-(\d{2})")
_PITFALL_INLINE_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_PITFALL_FIELD_RE = re.compile(r"^\s*[-*]\s*\*\*([^*]+)\*\*\s*[：:]\s*(.*)$")
_CLIENT_PLACEHOLDER_MARKERS = ("必填", "待填", "如 ", "model-id", "tbd", "todo", "placeholder", "<")


def _extract_strict_enum(raw_val: str, valid_set: frozenset[str]) -> str:
    """Parse a single closed-set enum token; reject multi-choice pipes (`|`) or hyphenated suffixes."""
    s = raw_val.strip()
    if not s or "|" in s:
        return ""
    if s.startswith("`"):
        end_bt = s.find("`", 1)
        if end_bt == -1:
            return ""
        tok = s[1:end_bt].strip().lower()
        rest = s[end_bt + 1:].strip()
    else:
        m = re.match(r"^([a-z][a-z0-9_-]*)(.*)$", s, re.I)
        if not m:
            return ""
        tok = m.group(1).lower()
        rest = m.group(2).strip()
    if tok not in valid_set:
        return ""
    # Allow optional trailing explanation only after clear separator (paren/colon/comma/dash), never extra bare enum words
    if rest and rest[0] not in ("(", "（", ":", "：", ",", "，", ";", "；", "—", "·"):
        return ""
    return tok


def _valid_client_model(raw_val: str) -> bool:
    s = raw_val.strip().strip("`")
    if not s:
        return False
    low = s.lower()
    if low in {"n/a", "na", "none", "tbd", "todo", "-"}:
        return False
    if any(m in low for m in _CLIENT_PLACEHOLDER_MARKERS):
        return False
    # Strip optional parenthetical note after client/model pair
    head = re.split(r"[（(]", s, maxsplit=1)[0].strip()
    if head.lower() in {"n/a", "na", "none", "tbd", "todo", "-"}:
        return False
    if "/" not in head:
        return False
    left, right = [p.strip() for p in head.split("/", 1)]
    if len(left) < 2 or len(right) < 2:
        return False
    if left.lower() in {"none", "n/a", "na", "-"} or right.lower() in {"none", "n/a", "na", "-"}:
        return False
    return True


def check_pitfall_entries(root: pathlib.Path, since_date: str = "") -> dict[str, Any]:
    """Validate structured pitfall metadata (`client/model`, `obstacle_type`, `methodology_action`).

    Applies to any entry explicitly declaring structured triage fields OR dated >= `since_date`
    (defaulting to `2026-12-22` in DEFAULT_PROFILE), supporting `K-YYYY-MM-DD-*`, `K-YYYY-MM-NNN`,
    `K-MMDD-*` (inferring year from `坑清单-YYYY-MM.md`), and `坑YYYYMMDD-NN`.
    """
    candidates: list[pathlib.Path] = []
    cur_dir = root / "Docs/Current"
    if cur_dir.is_dir():
        p_main = cur_dir / "pitfall-log.md"
        if p_main.is_file():
            candidates.append(p_main)
        for p_zh in sorted(cur_dir.glob("坑清单*.md")):
            if p_zh.is_file() and p_zh not in candidates:
                candidates.append(p_zh)

    checked = 0
    invalid: list[dict[str, Any]] = []
    cutover = since_date.strip()

    for pf in candidates:
        rel = str(pf.relative_to(root)).replace("\\", "/")
        ym_m = _PITFALL_FILE_YM_RE.search(pf.name)
        file_year = ym_m.group(1) if ym_m else ""
        lines = pf.read_text(encoding="utf-8", errors="replace").splitlines()
        in_fence = False
        entries: list[tuple[str, int, str, bool, list[str]]] = []
        cur_id = ""
        cur_line = 0
        cur_date = ""
        cur_exact = False
        cur_body: list[str] = []

        def _flush() -> None:
            if cur_id:
                entries.append((cur_id, cur_line, cur_date, cur_exact, list(cur_body)))

        for idx, line in enumerate(lines, 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            hm = _PITFALL_HEADING_RE.match(line)
            if hm:
                _flush()
                cur_id = hm.group(1)
                cur_line = idx
                cur_body = []
                cur_exact = False
                if hm.group(2) and hm.group(3) and hm.group(4):
                    cur_date = f"{hm.group(2)}-{hm.group(3)}-{hm.group(4)}"
                    cur_exact = True
                elif hm.group(5) and hm.group(6):
                    cur_date = f"{hm.group(5)}-{hm.group(6)}-01"
                elif hm.group(7) and hm.group(8) and file_year:
                    cur_date = f"{file_year}-{hm.group(7)}-{hm.group(8)}"
                    cur_exact = True
                elif hm.group(9) and hm.group(10) and hm.group(11):
                    cur_date = f"{hm.group(9)}-{hm.group(10)}-{hm.group(11)}"
                    cur_exact = True
                else:
                    cur_date = ""
                if not cur_exact:
                    dm = _PITFALL_INLINE_DATE_RE.search(line)
                    if dm:
                        cur_date = dm.group(1)
                        cur_exact = True
            elif line.startswith("## ") and cur_id:
                _flush()
                cur_id = ""
                cur_body = []
            elif cur_id:
                cur_body.append(line)
        _flush()

        for eid, lineno, edate, exact_date, body in entries:
            fields: dict[str, str] = {}
            for bl in body:
                fm = _PITFALL_FIELD_RE.match(bl)
                if fm:
                    key = fm.group(1).strip().lower()
                    val = fm.group(2).strip()
                    fields[key] = val
                if not exact_date:
                    dm = _PITFALL_INLINE_DATE_RE.search(bl)
                    if dm:
                        edate = dm.group(1)
                        exact_date = True

            has_structured = any(
                k in fields for k in ("障碍类别", "obstacle_type", "方法论处置", "methodology_action")
            )
            after_cutover = bool(cutover and edate and edate >= cutover)
            if not (has_structured or after_cutover):
                continue

            checked += 1
            entry_errs: list[str] = []
            cm = (
                fields.get("客户端与模型")
                or fields.get("client/model")
                or fields.get("client_model")
                or ""
            ).strip()
            if not _valid_client_model(cm):
                entry_errs.append("invalid_or_missing_client_model")

            raw_obs = fields.get("障碍类别") or fields.get("obstacle_type") or ""
            obs_tok = _extract_strict_enum(raw_obs, VALID_OBSTACLE_TYPES)
            if not obs_tok:
                entry_errs.append("invalid_obstacle_type")

            raw_act = fields.get("方法论处置") or fields.get("methodology_action") or ""
            act_tok = _extract_strict_enum(raw_act, VALID_METHODOLOGY_ACTIONS)
            if not act_tok:
                entry_errs.append("invalid_methodology_action")

            if entry_errs:
                invalid.append({"file": f"{rel}:{lineno}", "id": eid, "date": edate, "errors": entry_errs})

    return {"since_date": cutover, "checked": checked, "invalid": invalid}


def verify_repo(
    root: pathlib.Path,
    profile: dict[str, Any],
    ignore_evidence_paths: set[str] | None = None,
    check_evidence_json: bool = True,
    allowed_self_json: str = "",
) -> dict[str, Any]:
    errors: list[str] = []
    root_res = root.resolve()
    allowed_res = _resolve_under_root(root_res, allowed_self_json) if allowed_self_json else None
    ignore_ev: set[str] = set()
    unauthorized_skips: list[str] = []
    for raw_p in sorted(ignore_evidence_paths or set()):
        if not raw_p:
            continue
        cand_res = _resolve_under_root(root_res, raw_p)
        if allowed_res is not None and cand_res is not None and cand_res == allowed_res:
            ignore_ev.add(str(cand_res.relative_to(root_res)).replace("\\", "/"))
        else:
            unauthorized_skips.append(raw_p)
    if unauthorized_skips:
        errors.append(f"unauthorized --skip-self-json without matching --json-out: {unauthorized_skips}")
    req_files: list[str] = list(profile.get("required_files", []))

    # 1. 必需文件
    file_status = {f: (root / f).exists() for f in req_files}
    missing_files = [f for f, ok in file_status.items() if not ok]
    if missing_files:
        errors.append(f"missing required files: {missing_files}")

    # 2. Markdown 相对链接检查（含 Skill）
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    broken_links: list[dict[str, str]] = []
    checked_links = 0
    handoff = {"checked": False, "structured": False, "error": ""}
    md_files = list(root.glob("*.md")) + list((root / "Docs").rglob("*.md"))
    skill_rel = profile.get("skill_md", ".opencode/skills/agent-workflow/SKILL.md")
    skill_md = root / skill_rel
    if skill_md.exists():
        md_files.append(skill_md)

    exclude_markers: dict[str, str] = dict(profile.get("review_doc_exclude_after_marker", {}))
    exclude_prefixes: tuple[str, ...] = tuple(
        str(p).replace("\\", "/") for p in profile.get("link_check_exclude_prefixes", [])
    )
    for md in md_files:
        rel = str(md.relative_to(root)).replace("\\", "/")
        if exclude_prefixes and any(rel.startswith(pref) for pref in exclude_prefixes):
            continue
        text = md.read_text(encoding="utf-8")
        if rel == "Docs/Current/session-active.md" and rel in req_files:
            # Only load the verifier's sibling, never a module in the target project.
            ledger = pathlib.Path(__file__).resolve().with_name("session_ledger_check.py")
            structured, issue = runpy.run_path(str(ledger))["inspect_handoff"](text)
            handoff.update(checked=True, structured=structured, error=issue)
            if issue:
                errors.append("invalid session handoff: " + issue)
        marker = exclude_markers.get(rel)
        if marker and marker in text:
            text = text.split(marker, 1)[0]
        for m in link_re.finditer(text):
            href = m.group(1).strip()
            if href.startswith(("http://", "https://", "#", "mailto:")):
                continue
            hp = href.split("#")[0]
            if not hp:
                continue
            checked_links += 1
            if hp.startswith("file:///"):
                target_p = pathlib.Path(hp[len("file:///"):])
                if not target_p.exists():
                    broken_links.append({"file": rel, "href": href})
            elif not (md.parent / hp).resolve().exists():
                broken_links.append({"file": rel, "href": href})
    if broken_links:
        errors.append(f"broken markdown links: {broken_links}")

    # 3. AGENTS.md §x.y 章节引用检查
    agents_sections = extract_agents_sections((root / "AGENTS.md").read_text(encoding="utf-8")) if (root / "AGENTS.md").exists() else set()
    sec_ref_re = re.compile(r"AGENTS\.md\s*§(\d+(?:\.\d+)?)")
    bad_section_refs: list[dict[str, str]] = []
    checked_sec_refs = 0
    for md in md_files:
        rel = str(md.relative_to(root)).replace("\\", "/")
        text = md.read_text(encoding="utf-8")
        marker = exclude_markers.get(rel)
        if marker and marker in text:
            text = text.split(marker, 1)[0]
        for lineno, line in enumerate(text.splitlines(), 1):
            for m in sec_ref_re.finditer(line):
                checked_sec_refs += 1
                sec = m.group(1)
                if sec not in agents_sections:
                    bad_section_refs.append({"file": f"{rel}:{lineno}", "section": f"§{sec}"})
    if bad_section_refs:
        errors.append(f"non-existent AGENTS.md section references: {bad_section_refs}")

    # 4. opencode.jsonc 解析与回归夹具
    oc_path = root / "opencode.jsonc"
    perm_failures: list[dict[str, Any]] = []
    oc_parsed = False
    perm_fixtures = profile.get("permission_fixtures", [])
    if oc_path.exists():
        try:
            oc_cfg = json.loads(strip_jsonc_comments(oc_path.read_text(encoding="utf-8")))
            oc_parsed = True
            perms = oc_cfg.get("permissions", [])
            for item in perm_fixtures:
                action, resource, expected = item[0], item[1], item[2]
                actual = eval_permission(perms, action, resource, ignore_case=True)
                if actual != expected:
                    perm_failures.append({"action": action, "resource": resource, "expected": expected, "actual": actual})
        except Exception as exc:
            errors.append(f"opencode.jsonc parse failed: {exc}")
    if perm_failures:
        errors.append(f"opencode.jsonc permission fixture failures: {perm_failures}")

    # 5. evidence 路径与 JSON 结构校验（覆盖任务清单引用 + 磁盘上所有 evidence/*/*.json 防漏检）
    task_file = root / profile.get("task_board_file", "Docs/Current/task-board.md")
    ev_missing: list[str] = []
    ev_invalid_json: list[str] = []
    ev_checked: list[str] = []
    seen: set[str] = set()
    if task_file.exists():
        # W07: 完整匹配含中文/Unicode 的证据路径，杜绝中文文件名被截断成父目录而误判通过
        ev_re = re.compile(r"Docs/Current/evidence/[^\s`\"'()\[\]<>|;,，。；：]+")
        for m in ev_re.finditer(task_file.read_text(encoding="utf-8")):
            rel_ev = m.group(0).rstrip(".,)")
            if "<" in rel_ev or rel_ev in seen or rel_ev in ignore_ev:
                continue
            seen.add(rel_ev)
            ev_checked.append(rel_ev)
            resolved_ev = _resolve_under_root(root_res, rel_ev)
            if resolved_ev is None or not resolved_ev.exists():
                ev_missing.append(rel_ev)
            elif resolved_ev.is_dir():
                if not rel_ev.endswith("/") or not any(p.is_file() and p.stat().st_size > 0 for p in resolved_ev.rglob("*")):
                    ev_missing.append(rel_ev)
            elif resolved_ev.is_file() and resolved_ev.stat().st_size == 0:
                ev_missing.append(rel_ev)
            elif check_evidence_json and resolved_ev.is_file() and resolved_ev.suffix == ".json":
                ev_invalid_json.extend(validate_evidence_json(resolved_ev))

    ev_root = root / "Docs/Current/evidence"
    if ev_root.exists():
        for jf in sorted(ev_root.rglob("*.json")):
            rel_jf = str(jf.relative_to(root)).replace("\\", "/")
            if rel_jf in seen or rel_jf in ignore_ev:
                continue
            seen.add(rel_jf)
            ev_checked.append(rel_jf)
            if jf.stat().st_size == 0:
                ev_missing.append(rel_jf)
            elif check_evidence_json:
                ev_invalid_json.extend(validate_evidence_json(jf))
    if ev_missing:
        errors.append(f"missing or empty evidence paths: {ev_missing}")
    if ev_invalid_json:
        errors.append(f"invalid or failed evidence JSON: {ev_invalid_json}")

    # 6. 任务清单 DAG 校验（depends_on 存在性与无环）
    task_graph = check_task_board_dag(task_file)
    if task_graph["duplicate_ids"]:
        errors.append(f"duplicate task IDs in task board: {task_graph['duplicate_ids']}")
    if task_graph["missing_deps"]:
        errors.append(f"missing task dependencies in task board: {task_graph['missing_deps']}")
    if task_graph["cycles"]:
        errors.append(f"cyclic task dependencies in task board: {task_graph['cycles']}")

    # 7. 未渲染占位符检查（正式接入项目不得残留 {{...}} 原始占位符）
    placeholder_re = re.compile(r"\{\{[A-Z0-9_]+\}\}")
    unrendered_placeholders: list[dict[str, str]] = []
    placeholder_targets = [
        "AGENTS.md",
        "Docs/Current/project-fingerprint.md",
        "Docs/Current/session-active.md",
        "Docs/Architecture/project-conventions.md",
    ]
    for rel_p in placeholder_targets:
        tp = root / rel_p
        if not tp.exists():
            continue
        for lineno, line in enumerate(tp.read_text(encoding="utf-8").splitlines(), 1):
            for m in placeholder_re.finditer(line):
                unrendered_placeholders.append({"file": f"{rel_p}:{lineno}", "token": m.group(0)})
    if unrendered_placeholders:
        errors.append(f"unrendered template placeholders: {unrendered_placeholders}")

    # 8. 结构化坑单/碰壁分诊字段校验（对声明分诊字段或日期 >= pitfall_schema_since 的条目生效，兼容旧账）
    pitfall_check = check_pitfall_entries(root, since_date=str(profile.get("pitfall_schema_since", "") or ""))
    if pitfall_check["invalid"]:
        errors.append(f"invalid structured pitfall entries: {pitfall_check['invalid']}")

    return {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "root": str(root),
        "profile": profile.get("name", "generic"),
        "evidence_level": "E2",
        "exit_code": 0 if not errors else 1,
        "coverage": {
            "executed": 8 + int(handoff["checked"]),
            "compared": len(req_files) + checked_links + checked_sec_refs + len(perm_fixtures) + len(ev_checked) + 1 + pitfall_check["checked"] + int(handoff["checked"]),
            "skipped": sorted(ignore_ev),
            "skipped_required": unauthorized_skips,
        },
        "checks": {
            "required_files": {"total": len(req_files), "missing": missing_files, "details": file_status},
            "markdown_links": {"checked": checked_links, "broken": broken_links},
            "section_refs": {"agents_sections": sorted(agents_sections), "checked": checked_sec_refs, "invalid": bad_section_refs},
            "opencode_permissions": {"parsed": oc_parsed, "fixture_count": len(perm_fixtures), "fixture_failures": perm_failures},
            "evidence_paths": {"checked": ev_checked, "missing_or_empty": ev_missing, "invalid_json": ev_invalid_json},
            "task_graph": task_graph,
            "unrendered_placeholders": unrendered_placeholders,
            "pitfall_entries": pitfall_check,
            "session_handoff": handoff,
        },
        "errors": errors,
    }


TEMPLATE_OPENCODE_REL = "framework/project-template/opencode.jsonc"
FIXTURE_REL = "tests/fixtures/pass-minimal"


KNOWN_BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".zip", ".gz", ".woff", ".woff2", ".ttf", ".otf", ".exe", ".dll", ".so", ".dylib"}

BINARY_MAGIC_PREFIXES: dict[str, tuple[bytes, ...]] = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".ico": (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"),
    ".pdf": (b"%PDF-",),
    ".zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".gz": (b"\x1f\x8b",),
    ".woff": (b"wOFF",),
    ".woff2": (b"wOF2",),
    ".ttf": (b"\x00\x01\x00\x00", b"true"),
    ".otf": (b"OTTO",),
    ".exe": (b"MZ",),
    ".dll": (b"MZ",),
    ".so": (b"\x7fELF",),
    ".dylib": (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe"),
}


def _has_valid_binary_magic(suffix: str, head: bytes) -> bool:
    if suffix == ".webp":
        return len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    prefixes = BINARY_MAGIC_PREFIXES.get(suffix)
    if not prefixes:
        return False
    return any(head.startswith(pref) for pref in prefixes)


def _scan_paths_for_leaks(
    framework_root: pathlib.Path,
    targets: list[pathlib.Path],
    terms: list[str],
) -> tuple[int, list[dict[str, Any]]]:
    leaks: list[dict[str, Any]] = []
    checked_files = 0
    seen_files: set[pathlib.Path] = set()
    for target in targets:
        if not target.exists():
            continue
        files = [target] if target.is_file() else list(target.rglob("*"))
        for f in files:
            if not f.is_file() or "__pycache__" in f.parts or ".git" in f.parts or f.suffix == ".pyc":
                continue
            rf = f.resolve()
            if rf in seen_files:
                continue
            seen_files.add(rf)
            rel = str(f.relative_to(framework_root)).replace("\\", "/")
            if rel == LOCAL_FORBIDDEN_TERMS_REL:
                continue
            checked_files += 1
            sfx = f.suffix.lower()
            if sfx in KNOWN_BINARY_SUFFIXES:
                raw_bytes = f.read_bytes()
                if _has_valid_binary_magic(sfx, raw_bytes[:16]):
                    # For valid PNGs, inspect post-IEND trailing data and text chunks so secrets cannot hide in trailers
                    if sfx == ".png":
                        iend_idx = raw_bytes.find(b"IEND")
                        probe_text = raw_bytes[iend_idx + 8:].decode("latin-1") if iend_idx != -1 else ""
                        if probe_text:
                            low_probe = probe_text.lower()
                            if any(term.lower() in low_probe for term in terms):
                                leaks.append({"file": rel, "line": 0, "rule_id": "png_trailer_forbidden_term"})
                            if BUILTIN_LEAK_RE.search(probe_text):
                                leaks.append({"file": rel, "line": 0, "rule_id": "png_trailer_leak_pattern"})
                    continue
                leaks.append({"file": rel, "line": 0, "rule_id": "spoofed_binary_extension"})
            try:
                text = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                leaks.append({"file": rel, "line": 0, "rule_id": "undecodable_non_binary_file"})
                continue
            # W08: 严禁在输出中回显匹配到的私词或密钥原值，仅报告规则 ID、行号与计数
            lines = text.splitlines()
            for lineno, line in enumerate(lines, 1):
                low_line = line.lower()
                if any(term.lower() in low_line for term in terms):
                    leaks.append({"file": rel, "line": lineno, "rule_id": "forbidden_term_match"})
                if BUILTIN_LEAK_RE.search(line):
                    leaks.append({"file": rel, "line": lineno, "rule_id": "builtin_leak_pattern"})
    return checked_files, leaks


def check_templates_clean(
    framework_root: pathlib.Path,
    extra_terms: list[str] | None = None,
    extra_terms_file: str = "",
    require_forbidden_terms: bool = False,
) -> dict[str, Any]:
    """校验框架仓自身的 framework/（模板、Skill、模式、约束、Profile）、packages/ 与 tools/ 无特定业务/个人路径泄漏，且模板 opencode.jsonc 可解析。"""
    terms = load_forbidden_terms(framework_root, extra_file=extra_terms_file, extra_terms=extra_terms)
    scan_dirs = [
        framework_root / "framework",
        framework_root / "packages",
        framework_root / "tools",
    ]
    checked_files, leaks = _scan_paths_for_leaks(framework_root, scan_dirs, terms)
    if require_forbidden_terms and not terms:
        leaks.append({"file": LOCAL_FORBIDDEN_TERMS_REL, "line": 0, "rule_id": "missing_required_forbidden_terms"})

    oc_tpl = framework_root / TEMPLATE_OPENCODE_REL
    oc_ok = False
    oc_err = ""
    if oc_tpl.exists():
        try:
            json.loads(strip_jsonc_comments(oc_tpl.read_text(encoding="utf-8")))
            oc_ok = True
        except Exception as exc:
            oc_err = str(exc)

    ok = not leaks and oc_ok
    return {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "framework_root": str(framework_root),
        "exit_code": 0 if ok else 1,
        "checked_files": checked_files,
        "forbidden_terms_count": len(terms),
        "template_leaks": leaks,
        "templates_opencode_jsonc_valid": oc_ok,
        "templates_opencode_jsonc_error": oc_err,
    }


def check_repo_leaks(
    framework_root: pathlib.Path,
    extra_terms: list[str] | None = None,
    extra_terms_file: str = "",
    require_forbidden_terms: bool = False,
) -> dict[str, Any]:
    """全仓脱敏扫描：覆盖根目录全部文件（含 LICENSE/NOTICE/VERSION/.gitignore/CHANGELOG/README/pyproject.toml）、.github/、docs/、framework/、packages/、tools/、tests/ 及所有 Git 已跟踪文件。"""
    terms = load_forbidden_terms(framework_root, extra_file=extra_terms_file, extra_terms=extra_terms)
    targets: list[pathlib.Path] = [
        *sorted(p for p in framework_root.iterdir() if p.is_file()),
        framework_root / ".github",
        framework_root / "docs",
        framework_root / "framework",
        framework_root / "packages",
        framework_root / "tools",
        framework_root / "tests",
    ]
    git_errors: list[dict[str, Any]] = []
    if (framework_root / ".git").exists():
        try:
            tracked = subprocess.check_output(
                ["git", "--no-optional-locks", "-C", str(framework_root), "ls-files", "-z"],
                stderr=subprocess.DEVNULL,
            ).split(b"\x00")
            for raw in tracked:
                if not raw:
                    continue
                p = framework_root / raw.decode("utf-8", "replace")
                if p.is_file():
                    targets.append(p)
        except Exception:
            git_errors.append({"file": ".git", "line": 0, "rule_id": "git_ls_files_failed"})
    checked_files, leaks = _scan_paths_for_leaks(framework_root, targets, terms)
    leaks.extend(git_errors)
    if require_forbidden_terms and not terms:
        leaks.append({"file": LOCAL_FORBIDDEN_TERMS_REL, "line": 0, "rule_id": "missing_required_forbidden_terms"})
    return {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "framework_root": str(framework_root),
        "exit_code": 0 if not leaks else 1,
        "checked_files": checked_files,
        "forbidden_terms_count": len(terms),
        "repo_leaks": leaks,
    }


def run_selftest(framework_root: pathlib.Path) -> int:
    """对 tests/fixtures/pass-minimal 与 framework/ 注入故障，确认全部报红；并验证初始化器与 Profile 一致性。"""
    if not __debug__:
        print("[FAIL] --selftest requires Python assertions enabled (do not run with -O)", file=sys.stderr)
        return 1
    # Check the opt-in packet reviewer in isolation without changing legacy validation.
    runpy.run_path(str(framework_root / "tools/lead_review.py"))["selftest"]()
    fixture_src = framework_root / FIXTURE_REL
    if not fixture_src.exists():
        print(f"[FAIL] Missing {FIXTURE_REL}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="aaw_selftest_") as tmp:
        tmp_path = pathlib.Path(tmp)
        repo = tmp_path / "repo"
        shutil.copytree(fixture_src, repo)

        # Case 0: 基线必须 PASS
        r0 = verify_repo(repo, dict(DEFAULT_PROFILE))
        assert r0["exit_code"] == 0, f"Baseline pass-minimal failed: {r0}"

        # Case 1: 注入不存在章节 §5.4
        p_arch = repo / "Docs/Archive/README.md"
        orig_arch = p_arch.read_text(encoding="utf-8")
        p_arch.write_text(orig_arch + "\n坏引用：AGENTS.md §5.4\n", encoding="utf-8")
        r1 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_arch.write_text(orig_arch, encoding="utf-8")
        assert r1["exit_code"] == 1 and r1["checks"]["section_refs"]["invalid"], f"Case 1 failed: {r1}"

        # Case 2: SKILL.md 注入断链
        p_skill = repo / ".opencode/skills/agent-workflow/SKILL.md"
        orig_skill = p_skill.read_text(encoding="utf-8")
        p_skill.write_text(orig_skill + "\n[broken](missing.md)\n", encoding="utf-8")
        r2 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_skill.write_text(orig_skill, encoding="utf-8")
        assert r2["exit_code"] == 1 and r2["checks"]["markdown_links"]["broken"], f"Case 2 failed: {r2}"

        # Case 3: evidence JSON 写入 {} 空对象
        p_ev = repo / "Docs/Current/evidence/bootstrap/verify.json"
        orig_ev = p_ev.read_text(encoding="utf-8")
        p_ev.write_text("{}", encoding="utf-8")
        r3 = verify_repo(repo, dict(DEFAULT_PROFILE))
        assert r3["exit_code"] == 1 and r3["checks"]["evidence_paths"]["invalid_json"], f"Case 3 failed: {r3}"

        # Case 4: evidence JSON 写入 {"exit_code": 1}
        p_ev.write_text('{"exit_code": 1, "errors": ["fail"]}', encoding="utf-8")
        r4 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_ev.write_text(orig_ev, encoding="utf-8")
        assert r4["exit_code"] == 1 and r4["checks"]["evidence_paths"]["invalid_json"], f"Case 4 failed: {r4}"

        # Case 5: opencode.jsonc 退化回 **/dist/** 漏拦根路径 dist/app.js
        p_oc = repo / "opencode.jsonc"
        orig_oc = p_oc.read_text(encoding="utf-8")
        p_oc.write_text(orig_oc.replace('"dist/*"', '"**/dist/**"'), encoding="utf-8")
        r5 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_oc.write_text(orig_oc, encoding="utf-8")
        assert r5["exit_code"] == 1 and any(f["resource"] == "dist/app.js" for f in r5["checks"]["opencode_permissions"]["fixture_failures"]), f"Case 5 failed: {r5}"

        # Case 6: 框架模板与全仓扫描阳性对照（纯虚构业务词注入 CHANGELOG / framework / tools 必须全部拦截）
        fw_copy = tmp_path / "fw"
        shutil.copytree(framework_root / "framework", fw_copy / "framework")
        shutil.copy2(framework_root / "CHANGELOG.md", fw_copy / "CHANGELOG.md")
        synthetic_secret = "AcmeSecretProj_XYZ"
        r6_clean = check_templates_clean(fw_copy, extra_terms=[synthetic_secret])
        assert r6_clean["exit_code"] == 0, f"Clean template scan failed: {r6_clean}"
        p_tpl = fw_copy / "framework/project-template/AGENTS.md"
        p_tpl.write_text(p_tpl.read_text(encoding="utf-8") + f"\n{synthetic_secret} leak\n", encoding="utf-8")
        r6_leak = check_templates_clean(fw_copy, extra_terms=[synthetic_secret])
        assert r6_leak["exit_code"] == 1 and r6_leak["template_leaks"], f"Case 6 failed: {r6_leak}"
        p_cl = fw_copy / "CHANGELOG.md"
        p_cl.write_text(p_cl.read_text(encoding="utf-8") + f"\n{synthetic_secret} changelog leak\n", encoding="utf-8")
        r6_repo = check_repo_leaks(fw_copy, extra_terms=[synthetic_secret])
        assert r6_repo["exit_code"] == 1 and any(x["file"] == "CHANGELOG.md" for x in r6_repo["repo_leaks"]), f"Case 6b failed: {r6_repo}"

        # Case 7: 未在任务清单登记的孤立空 evidence JSON 也必须被拦截
        dangling = repo / "Docs/Current/evidence/unregistered/verify.json"
        dangling.parent.mkdir(parents=True, exist_ok=True)
        dangling.write_text("{}", encoding="utf-8")
        r7 = verify_repo(repo, dict(DEFAULT_PROFILE))
        shutil.rmtree(dangling.parent)
        assert r7["exit_code"] == 1 and r7["checks"]["evidence_paths"]["invalid_json"], f"Case 7 failed: {r7}"

        # Case 8: 对每个 Profile 用 tools/init_project.py 真实初始化空项目，写入 bootstrap 证据后必须校验通过
        sys.path.insert(0, str(framework_root / "tools"))
        import init_project  # noqa: E402

        profile_names = sorted(p.parent.name for p in (framework_root / "framework/profiles").glob("*/profile.json"))
        assert "generic" in profile_names, "Case 8 failed: framework/profiles/generic/profile.json missing"
        for prof_name in profile_names:
            proj = tmp_path / f"init_{prof_name}"
            with contextlib.redirect_stdout(io.StringIO()):
                rc = init_project.main(["--target", str(proj), "--name", "SampleApp", "--profile", prof_name, "--date", "2026-01-01"])
            assert rc == 0, f"Case 8 failed: init_project rc={rc} for profile {prof_name}"
            boot_ev = proj / "Docs/Current/evidence/bootstrap"
            boot_ev.mkdir(parents=True, exist_ok=True)
            (boot_ev / "README.md").write_text("# Bootstrap\n", encoding="utf-8")
            (boot_ev / "verify.json").write_text(json.dumps({
                "task_id": "BOOTSTRAP-001",
                "timestamp": "2026-01-01T00:00:00+08:00",
                "evidence_level": "E2",
                "exit_code": 0,
                "coverage": {"executed": 1, "compared": 1, "skipped": [], "skipped_required": []},
                "commands": [{"command": "verify_workflow.py", "cwd": str(proj), "exit_code": 0}],
            }), encoding="utf-8")
            r8 = verify_repo(proj, load_profile(str(proj / "workflow.profile.json")))
            assert r8["exit_code"] == 0, f"Case 8 ({prof_name} init simulation) failed: {r8['errors']}"
            agents_text = (proj / "AGENTS.md").read_text(encoding="utf-8")
            assert "{{PROJECT_NAME}}" not in agents_text, f"Case 8 failed: placeholder not rendered for {prof_name}"

        # Case 9: 目标已存在文件时 init_project 必须拒绝覆盖（退出码 2 且不写任何文件）
        conflict = tmp_path / "init_conflict"
        conflict.mkdir()
        (conflict / "AGENTS.md").write_text("custom rules\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc9 = init_project.main(["--target", str(conflict), "--name", "SampleApp"])
        assert rc9 == 2, f"Case 9 failed: expected rc=2, got {rc9}"
        assert (conflict / "AGENTS.md").read_text(encoding="utf-8") == "custom rules\n", "Case 9 failed: AGENTS.md overwritten"
        assert sorted(x.name for x in conflict.iterdir()) == ["AGENTS.md"], "Case 9 failed: files written despite conflict"

        # Case 10: framework/profiles/generic/profile.json 必须与内置 DEFAULT_PROFILE 一致（防双源漂移）
        generic = json.loads((framework_root / "framework/profiles/generic/profile.json").read_text(encoding="utf-8"))
        drift = [k for k in DEFAULT_PROFILE if generic.get(k) != DEFAULT_PROFILE[k]]
        assert not drift, f"Case 10 failed: generic profile drift on keys {drift}"

        # Case 11: Profile 扩展契约——每个 Profile 目录必须有 README.md，且 name/watch_paths/ledger_files 齐全
        for prof_name in profile_names:
            pdir = framework_root / "framework/profiles" / prof_name
            pdata = json.loads((pdir / "profile.json").read_text(encoding="utf-8"))
            assert (pdir / "README.md").exists(), f"Case 11 failed: {prof_name}/README.md missing"
            assert pdata.get("name") == prof_name, f"Case 11 failed: {prof_name}/profile.json name={pdata.get('name')!r}"
            assert pdata.get("watch_paths"), f"Case 11 failed: {prof_name}/profile.json missing watch_paths"
            assert pdata.get("ledger_files"), f"Case 11 failed: {prof_name}/profile.json missing ledger_files"

        # Case 12: task-board.md 注入幽灵依赖（depends_on 指向不存在任务 ID）必须被拦截
        p_tb = repo / "Docs/Current/task-board.md"
        orig_tb = p_tb.read_text(encoding="utf-8")
        p_tb.write_text(orig_tb + "\n```yaml\nid: TASK-001\ndepends_on: [TASK-GHOST]\n```\n", encoding="utf-8")
        r12 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_tb.write_text(orig_tb, encoding="utf-8")
        assert r12["exit_code"] == 1 and r12["checks"]["task_graph"]["missing_deps"], f"Case 12 failed: {r12}"

        # Case 13: task-board.md 注入循环依赖（TASK-A -> TASK-B -> TASK-A）必须被拦截
        p_tb.write_text(
            orig_tb + "\n```yaml\nid: TASK-A\ndepends_on: [TASK-B]\n```\n```yaml\nid: TASK-B\ndepends_on:\n  - TASK-A\n```\n",
            encoding="utf-8",
        )
        r13 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_tb.write_text(orig_tb, encoding="utf-8")
        assert r13["exit_code"] == 1 and r13["checks"]["task_graph"]["cycles"], f"Case 13 failed: {r13}"

        # Case 14: AGENTS.md 注入未渲染占位符 {{G0_COMMAND}} 必须被拦截
        p_ag = repo / "AGENTS.md"
        orig_ag = p_ag.read_text(encoding="utf-8")
        p_ag.write_text(orig_ag + "\n构建命令：{{G0_COMMAND}}\n", encoding="utf-8")
        r14 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_ag.write_text(orig_ag, encoding="utf-8")
        assert r14["exit_code"] == 1 and r14["checks"]["unrendered_placeholders"], f"Case 14 failed: {r14}"

        # Case 15: --mode 差异化实例化 + --all-client-skills 安装验证
        proj_learn = tmp_path / "init_learning_mode"
        with contextlib.redirect_stdout(io.StringIO()):
            rc15 = init_project.main([
                "--target", str(proj_learn),
                "--name", "LearnApp",
                "--profile", "generic",
                "--mode", "learning",
                "--all-client-skills",
                "--date", "2026-01-01",
            ])
        assert rc15 == 0, f"Case 15 failed: rc={rc15}"
        assert (proj_learn / "Docs/Current/progress.md").exists(), "Case 15 failed: learning mode missing progress.md"
        assert (proj_learn / "Docs/Current/agent-mailbox.md").exists(), "Case 15 failed: missing agent-mailbox.md"
        assert (proj_learn / "Docs/Research/README.md").exists(), "Case 15 failed: missing Docs/Research/README.md"
        assert (proj_learn / "Docs/Architecture/constraints/multi-agent-research-rigor.md").exists(), "Case 15 failed: missing constraint copy"
        assert (proj_learn / ".cursor/skills/agent-workflow/SKILL.md").exists(), "Case 15 failed: missing .cursor/skills copy"
        assert (proj_learn / ".claude/skills/agent-workflow/SKILL.md").exists(), "Case 15 failed: missing .claude/skills copy"

        # Case 16: 证据 JSON 严格类型反证（bool False / float 0.0 / 空 commands / 空白 command / coverage=0 / skipped_required 非空）
        base_ev = {
            "task_id": "T-16",
            "timestamp": "2026-01-01T00:00:00+08:00",
            "evidence_level": "E2",
            "exit_code": 0,
            "coverage": {"executed": 1, "compared": 1, "skipped": [], "skipped_required": []},
            "commands": [{"command": "pytest", "cwd": ".", "exit_code": 0}],
        }
        bad_payloads = [
            dict(base_ev, exit_code=False),
            dict(base_ev, exit_code=0.0),
            dict(base_ev, commands=[]),
            dict(base_ev, commands=[{"command": "pytest", "cwd": ".", "exit_code": False}]),
            dict(base_ev, commands=[{"command": "pytest", "cwd": ".", "exit_code": 0.0}]),
            dict(base_ev, commands=[{"command": "   ", "cwd": ".", "exit_code": 0}]),
            dict(base_ev, commands=[{"command": "pytest", "cwd": "", "exit_code": 0}]),
            {k: v for k, v in base_ev.items() if k != "coverage"},
            dict(base_ev, coverage={"executed": 0, "compared": 1, "skipped": [], "skipped_required": []}),
            dict(base_ev, coverage={"executed": 1, "compared": 0, "skipped": [], "skipped_required": []}),
            dict(base_ev, coverage={"executed": 1, "compared": 1, "skipped": ["a"], "skipped_required": ["a"]}),
        ]
        for b_idx, payload in enumerate(bad_payloads):
            p_ev.write_text(json.dumps(payload), encoding="utf-8")
            r16 = verify_repo(repo, dict(DEFAULT_PROFILE))
            assert r16["exit_code"] == 1 and r16["checks"]["evidence_paths"]["invalid_json"], f"Case 16.{b_idx} failed: {payload}"
        # Case 16b/c: 失败 JSON 不能靠 --skip-self-json（未配匹配 --json-out，或误把 .Docs 当 Docs）洗白返 0
        p_ev.write_text(json.dumps(dict(base_ev, exit_code=1)), encoding="utf-8")
        r16b = verify_repo(repo, dict(DEFAULT_PROFILE), ignore_evidence_paths={"Docs/Current/evidence/bootstrap/verify.json"})
        assert r16b["exit_code"] == 1 and r16b["coverage"]["skipped_required"], f"Case 16b failed: {r16b}"
        r16c = verify_repo(
            repo,
            dict(DEFAULT_PROFILE),
            ignore_evidence_paths={"Docs/Current/evidence/bootstrap/verify.json"},
            allowed_self_json=".Docs/Current/evidence/bootstrap/verify.json",
        )
        assert r16c["exit_code"] == 1 and r16c["coverage"]["skipped_required"], f"Case 16c (.Docs bypass) failed: {r16c}"
        r16d = verify_repo(
            repo,
            dict(DEFAULT_PROFILE),
            ignore_evidence_paths={"Docs/Current/evidence/bootstrap/verify.json"},
            allowed_self_json=" Docs/Current/evidence/bootstrap/verify.json",
        )
        assert r16d["exit_code"] == 1 and r16d["coverage"]["skipped_required"], f"Case 16d (leading space bypass) failed: {r16d}"
        p_ev.write_text(orig_ev, encoding="utf-8")

        # Case 17: init_project 遇到缺失 recommended_constraints 必须在写盘前报错
        orig_cdir = init_project.CONSTRAINTS_DIR
        try:
            init_project.CONSTRAINTS_DIR = tmp_path / "empty_constraints"
            init_project.CONSTRAINTS_DIR.mkdir()
            failed_missing_c = False
            try:
                init_project.plan_copies([".opencode/skills"], [], {"label": "replicate", "recommended_constraints": ["no-such-constraint"]})
            except SystemExit:
                failed_missing_c = True
            assert failed_missing_c, "Case 17 failed: missing constraint did not raise SystemExit"
        finally:
            init_project.CONSTRAINTS_DIR = orig_cdir

        # Case 18: session_ledger_check 默认严格只读（stale 时返回 2 且不写 .ledger-pending.md；--write-marker 才写）
        import session_ledger_check  # noqa: E402
        sl_proj = tmp_path / "sl_proj"
        (sl_proj / "Docs/Current").mkdir(parents=True)
        (sl_proj / "src").mkdir()
        sa = sl_proj / "Docs/Current/session-active.md"
        sa.write_text("# active\nLegacy record\n", encoding="utf-8")
        os.utime(sa, (1700000000, 1700000000))
        sf = sl_proj / "src/app.py"
        sf.write_text("x = 1\n", encoding="utf-8")
        os.utime(sf, (1700000100, 1700000100))
        rc_ro, _ = session_ledger_check.run_check(sl_proj, "end", write_marker=False)
        assert rc_ro == 2 and not (sl_proj / session_ledger_check.MARKER_REL).exists(), "Case 18a failed: default read-only wrote marker"
        rc_wm, _ = session_ledger_check.run_check(sl_proj, "end", write_marker=True)
        assert rc_wm == 2 and (sl_proj / session_ledger_check.MARKER_REL).exists(), "Case 18b failed: --write-marker did not write marker"

        # Case 19: project_profiler 区分 docs_only / small_code / empty
        sys.path.insert(0, str(framework_root / "packages/wiki-framework/tools"))
        import project_profiler  # noqa: E402
        docs_dir = tmp_path / "docs_only_repo"
        docs_dir.mkdir()
        (docs_dir / "README.md").write_text("# Docs\n", encoding="utf-8")
        pr_docs = project_profiler.profile_project(docs_dir)
        assert pr_docs["material_type"] == "docs_only" and pr_docs["recommended_wiki_tier"] == "skip", pr_docs
        small_dir = tmp_path / "small_code_repo"
        small_dir.mkdir()
        (small_dir / "a.py").write_text("print(1)\n", encoding="utf-8")
        pr_small = project_profiler.profile_project(small_dir)
        assert pr_small["material_type"] == "small_code" and pr_small["recommended_wiki_tier"] == "skip", pr_small

        # Case 20: CLI 子进程退出码回归（合法 --check-repo-leaks 退出 0；坏根目录退出非 0）
        r_cli_ok = subprocess.run([sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()), "--check-repo-leaks"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        assert r_cli_ok.returncode == 0, f"Case 20a failed: rc={r_cli_ok.returncode}"
        r_cli_bad = subprocess.run([sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()), "--root", str(tmp_path / "nonexistent")],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        assert r_cli_bad.returncode != 0, f"Case 20b failed: rc={r_cli_bad.returncode}"

        # Case 21 (W07): 中文缺失证据路径不得被截断到父目录误判通过
        p_tb21 = repo / "Docs/Current/task-board.md"
        orig_tb21 = p_tb21.read_text(encoding="utf-8")
        p_tb21.write_text(orig_tb21.replace("bootstrap/README.md", "bootstrap/不存在.md"), encoding="utf-8")
        r21 = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_tb21.write_text(orig_tb21, encoding="utf-8")
        assert r21["exit_code"] == 1 and any("不存在.md" in x for x in r21["checks"]["evidence_paths"]["missing_or_empty"]), f"Case 21 failed: {r21}"

        # Case 22 (W07): 空/非字符串元数据及嵌套失败标记 (repository_gate.exit_code=1 / acceptance_complete=False) 必须拦截
        for bad_meta in (
            dict(base_ev, task_id=None, timestamp={}, evidence_level=[]),
            dict(base_ev, repository_gate={"exit_code": 1}),
            dict(base_ev, acceptance_complete=False),
        ):
            p_ev.write_text(json.dumps(bad_meta), encoding="utf-8")
            r22 = verify_repo(repo, dict(DEFAULT_PROFILE))
            assert r22["exit_code"] == 1 and r22["checks"]["evidence_paths"]["invalid_json"], f"Case 22 failed: {bad_meta}"
        p_ev.write_text(orig_ev, encoding="utf-8")

        # Case 23 (W08): 根文件 NOTICE 泄密必被拦截且报告绝不回显私词原值
        p_notice = fw_copy / "NOTICE"
        p_notice.write_text(f"Attribution {synthetic_secret}\n", encoding="utf-8")
        r23 = check_repo_leaks(fw_copy, extra_terms=[synthetic_secret])
        assert r23["exit_code"] == 1 and any(x["file"] == "NOTICE" for x in r23["repo_leaks"]), f"Case 23a failed: {r23}"
        assert synthetic_secret not in json.dumps(r23, ensure_ascii=False), f"Case 23b leaked raw secret into report: {r23}"
        p_notice.unlink()

        # Case 24: 伪装二进制扩展名（文本改名 .png 无魔数头）必须报 spoofed_binary_extension 并扫描文本内容
        spoof_dir = fw_copy / "docs"
        spoof_dir.mkdir(parents=True, exist_ok=True)
        spoof_png = spoof_dir / "fake_diagram.png"
        spoof_png.write_text(f"hidden {synthetic_secret} payload\n", encoding="utf-8")
        r24 = check_repo_leaks(fw_copy, extra_terms=[synthetic_secret])
        spoof_png.unlink()
        r24_rules = {x["rule_id"] for x in r24["repo_leaks"] if x["file"] == "docs/fake_diagram.png"}
        assert r24["exit_code"] == 1 and {"spoofed_binary_extension", "forbidden_term_match"} <= r24_rules, f"Case 24 failed: {r24}"
        assert synthetic_secret not in json.dumps(r24, ensure_ascii=False), f"Case 24 leaked raw secret: {r24}"

        # Case 25: --require-forbidden-terms 为空时必须 fail-closed；损坏的 .git 导致 git ls-files 失败时也必须 fail-closed
        p_tpl.write_text(p_tpl.read_text(encoding="utf-8").replace(f"\n{synthetic_secret} leak\n", ""), encoding="utf-8")
        p_cl.write_text(p_cl.read_text(encoding="utf-8").replace(f"\n{synthetic_secret} changelog leak\n", ""), encoding="utf-8")
        r25_empty_terms = check_repo_leaks(fw_copy, extra_terms=[], require_forbidden_terms=True)
        assert r25_empty_terms["exit_code"] == 1 and any(x["rule_id"] == "missing_required_forbidden_terms" for x in r25_empty_terms["repo_leaks"]), f"Case 25a failed: {r25_empty_terms}"
        bad_dotgit = fw_copy / ".git"
        bad_dotgit.write_text("gitdir: /nonexistent/broken/gitdir\n", encoding="utf-8")
        r25_bad_git = check_repo_leaks(fw_copy, extra_terms=[synthetic_secret])
        bad_dotgit.unlink()
        assert r25_bad_git["exit_code"] == 1 and any(x["rule_id"] == "git_ls_files_failed" for x in r25_bad_git["repo_leaks"]), f"Case 25b failed: {r25_bad_git}"

        # Case 26 (Wave A): 结构化坑单/碰壁分诊门禁（默认 cutover 生效、支持 K-MMDD、拦截占位符/多选管道/非法后缀）
        p_pit = repo / "Docs/Current/pitfall-log.md"
        orig_pit = p_pit.read_text(encoding="utf-8") if p_pit.exists() else ""
        p_pit.write_text(
            "# Pitfall Log\n\n"
            "## K-2026-11-01-legacy 旧条目无新字段\n- **现象**：历史记录\n\n"
            "## K-2026-12-22-good 合规结构化条目\n"
            "- **客户端与模型**：codex / gpt-6.3-astra\n"
            "- **障碍类别**：`tool_debt`\n"
            "- **方法论处置**：`fix_tool`（修复路径解析并补回归）\n",
            encoding="utf-8",
        )
        # Uses DEFAULT_PROFILE directly (verifies default pitfall_schema_since=2026-12-22 is active!)
        r26_ok = verify_repo(repo, dict(DEFAULT_PROFILE))
        assert r26_ok["exit_code"] == 0 and r26_ok["checks"]["pitfall_entries"]["checked"] == 1, f"Case 26a failed: {r26_ok}"

        bad_pitfalls = [
            ("post-cutover-missing", "## K-2026-12-22-001 缺全部新字段\n- **现象**：撞墙未分类\n"),
            ("template-copy-paste", "## K-2026-12-22-002 原样复制模板\n- **客户端与模型**：如 codex / model-id（必填）\n- **障碍类别**：`hard_boundary` | `tool_debt`\n- **方法论处置**：`keep` | `retire`\n"),
            ("client-only-no-model", "## K-2026-12-22-003 缺模型\n- **客户端与模型**：codex\n- **障碍类别**：`tool_debt`\n- **方法论处置**：`fix_tool`\n"),
            ("na-slash-placeholder", "## K-2026-12-22-004 N/A 占位符\n- **客户端与模型**：N/A\n- **障碍类别**：`tool_debt`\n- **方法论处置**：`fix_tool`\n"),
            ("hyphen-invalid-suffix", "## K-2026-11-01-bad-enum 非法后缀\n- **客户端与模型**：zcode / glm-5.4\n- **障碍类别**：`tool_debt-NOT_VALID`\n- **方法论处置**：`fix_tool-X`\n"),
            ("pipe-mixed-enum", "## K-2026-11-01-pipe-enum 多选管道\n- **客户端与模型**：zcode / glm-5.4\n- **障碍类别**：hard_boundary | magic_guess\n- **方法论处置**：keep | retire\n"),
        ]
        for lbl, body_txt in bad_pitfalls:
            p_pit.write_text("# Pitfall Log\n\n" + body_txt, encoding="utf-8")
            r26_bad = verify_repo(repo, dict(DEFAULT_PROFILE))
            assert r26_bad["exit_code"] == 1 and r26_bad["checks"]["pitfall_entries"]["invalid"], f"Case 26 ({lbl}) failed: {r26_bad}"

        # Also test real-world `坑清单-2026-12.md` with `K-1201-*` (pre-cutover passes) vs `K-1222-*` (even referencing older date in title!)
        p_zh_pit = repo / "Docs/Current/坑清单-2026-12.md"
        p_pit.write_text(orig_pit or "# Pitfall Log\n", encoding="utf-8")
        p_zh_pit.write_text("# 坑清单\n\n## K-1201-LEGACY 旧条目\n- **现象**：历史记录\n", encoding="utf-8")
        r26_zh_ok = verify_repo(repo, dict(DEFAULT_PROFILE))
        assert r26_zh_ok["exit_code"] == 0, f"Case 26 zh-legacy failed: {r26_zh_ok}"
        p_zh_pit.write_text("# 坑清单\n\n## K-1222-NEW 复盘 2026-11-09 缺字段\n- **现象**：标题带旧日期仍应按 K-1222 强校\n", encoding="utf-8")
        r26_zh_bad = verify_repo(repo, dict(DEFAULT_PROFILE))
        p_zh_pit.unlink()
        assert r26_zh_bad["exit_code"] == 1 and r26_zh_bad["checks"]["pitfall_entries"]["invalid"], f"Case 26 zh-new failed: {r26_zh_bad}"

        if orig_pit:
            p_pit.write_text(orig_pit, encoding="utf-8")
        elif p_pit.exists():
            p_pit.unlink()

        # Case 27 (Station 3/4): init_project 落盘文件归属与哈希 + --eject --dry-run / --apply 干净拔桩不伤业务与人工修改
        import diff_upgrade  # noqa: E402
        eject_dir = tmp_path / "eject_demo"
        eject_dir.mkdir()
        pre_agents = "# Preexisting Team AGENTS\nKeep me untouched.\n"
        (eject_dir / "AGENTS.md").write_text(pre_agents, encoding="utf-8")
        (eject_dir / "business_game.py").write_text("SCORE = 42\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc27_init = init_project.main([
                "--target", str(eject_dir), "--name", "EjectDemo", "--profile", "unity-2022",
                "--mode", "replicate", "--skip-existing",
            ])
        assert rc27_init == 0, f"Case 27a init rc={rc27_init}"
        led27 = json.loads((eject_dir / "workflow.profile.json").read_text(encoding="utf-8"))
        assert "AGENTS.md" in led27.get("preexisting_skipped", []) and "AGENTS.md" not in led27.get("managed_files", {}), f"Case 27a ownership wrong: {led27}"
        # Customize one framework-created file after install
        mod_rel = "Docs/Current/session-active.md"
        assert mod_rel in led27["managed_files"], f"Case 27b missing {mod_rel}"
        (eject_dir / mod_rel).write_text("# Custom Session Notes\nDo not delete!\n", encoding="utf-8")
        # Dry-run eject must delete nothing
        buf_dry = io.StringIO()
        with contextlib.redirect_stdout(buf_dry):
            rc27_dry = init_project.main(["--target", str(eject_dir), "--eject", "--dry-run"])
        dry27 = json.loads(buf_dry.getvalue())
        assert rc27_dry == 0 and dry27["dry_run"] is True and mod_rel in dry27["preserve_locally_modified"], f"Case 27c dry-run: {dry27}"
        assert len(dry27["removable_unmodified"]) >= 5 and dry27["removed"] == [], f"Case 27c unexpected removal: {dry27}"
        # Apply eject must remove ONLY unmodified framework files while keeping preexisting, modified, and business files
        buf_app = io.StringIO()
        with contextlib.redirect_stdout(buf_app):
            rc27_app = init_project.main(["--target", str(eject_dir), "--eject", "--apply"])
        app27 = json.loads(buf_app.getvalue())
        assert rc27_app == 0 and len(app27["removed"]) >= 5, f"Case 27d apply: {app27}"
        assert (eject_dir / "AGENTS.md").read_text(encoding="utf-8") == pre_agents, "Case 27d damaged preexisting AGENTS.md"
        assert (eject_dir / "business_game.py").read_text(encoding="utf-8") == "SCORE = 42\n", "Case 27d damaged business file"
        assert (eject_dir / mod_rel).read_text(encoding="utf-8") == "# Custom Session Notes\nDo not delete!\n", "Case 27d damaged modified file"
        assert not (eject_dir / app27["removed"][0]).exists(), "Case 27d unmodified managed file still exists"

        # Case 27e (P0-02): Customizing workflow.profile.json itself MUST prevent --eject --apply from deleting the ledger
        led_mod_dir = tmp_path / "eject_mod_ledger"
        with contextlib.redirect_stdout(io.StringIO()):
            assert init_project.main(["--target", str(led_mod_dir), "--name", "LedMod", "--profile", "generic"]) == 0
        lp27 = led_mod_dir / "workflow.profile.json"
        lp27_data = json.loads(lp27.read_text(encoding="utf-8"))
        lp27_data["custom_user_setting"] = {"keep": True}
        lp27_raw = json.dumps(lp27_data, ensure_ascii=False, indent=2) + "\n"
        lp27.write_text(lp27_raw, encoding="utf-8")
        buf_lm = io.StringIO()
        with contextlib.redirect_stdout(buf_lm):
            assert init_project.main(["--target", str(led_mod_dir), "--eject", "--apply"]) == 0
        lm_rep = json.loads(buf_lm.getvalue())
        assert lm_rep["removed_ledger"] is False and "workflow.profile.json" in lm_rep["preserve_locally_modified"], f"Case 27e: {lm_rep}"
        assert lp27.is_file() and lp27.read_text(encoding="utf-8") == lp27_raw, "Case 27e modified ledger was altered or deleted!"

        # Case 27f (P1-05): --skip-existing incremental add merges new & re-created managed files without claiming preexisting;
        # ledger write failure MUST return non-zero and report unregistered files.
        inc_dir = tmp_path / "eject_incremental"
        inc_dir.mkdir()
        (inc_dir / "AGENTS.md").write_text("# Old\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            assert init_project.main(["--target", str(inc_dir), "--name", "IncDemo", "--skip-existing"]) == 0
        # Simulate stale hash on a previously managed file, delete it, then re-create via --skip-existing -> hash must refresh!
        inc_lp = inc_dir / "workflow.profile.json"
        inc_led0 = json.loads(inc_lp.read_text(encoding="utf-8"))
        recreate_rel = "Docs/Current/task-board.md"
        inc_led0["managed_files"][recreate_rel]["sha256"] = "0" * 64
        inc_led0["ledger_self_sha256"] = init_project._canonical_ledger_self_sha(inc_led0)
        inc_lp.write_text(json.dumps(inc_led0, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (inc_dir / recreate_rel).unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            assert init_project.main(["--target", str(inc_dir), "--name", "IncDemo", "--skip-existing", "--codex-skill-dir"]) == 0
        inc_led = json.loads(inc_lp.read_text(encoding="utf-8"))
        assert any(k.startswith(".agents/skills/") for k in inc_led["managed_files"]), f"Case 27f incremental merge missing: {list(inc_led['managed_files'])[:5]}"
        assert "AGENTS.md" not in inc_led["managed_files"], "Case 27f falsely claimed preexisting AGENTS.md"
        assert inc_led["managed_files"][recreate_rel]["sha256"] != "0" * 64, "Case 27f P1-05A: recreated managed file kept stale hash!"
        buf_inc_ej = io.StringIO()
        with contextlib.redirect_stdout(buf_inc_ej):
            assert init_project.main(["--target", str(inc_dir), "--eject", "--dry-run"]) == 0
        inc_ej = json.loads(buf_inc_ej.getvalue())
        assert recreate_rel in inc_ej["removable_unmodified"] and recreate_rel not in inc_ej["preserve_locally_modified"], f"Case 27f P1-05A eject mismatch: {inc_ej}"
        # P1-05B: Unwritable/corrupt ledger during incremental write MUST fail non-zero with unregistered_written_files
        (inc_dir / recreate_rel).unlink()
        inc_lp.write_text("{corrupt json", encoding="utf-8")
        buf_led_err = io.StringIO()
        with contextlib.redirect_stdout(buf_led_err):
            rc_led_err = init_project.main(["--target", str(inc_dir), "--name", "IncDemo", "--skip-existing"])
        led_err = json.loads(buf_led_err.getvalue())
        assert rc_led_err != 0 and led_err.get("error") == "LEDGER_UPDATE_FAILED" and recreate_rel in (led_err.get("unregistered_written_files") or []), f"Case 27f P1-05B: rc={rc_led_err} {led_err}"

        # Case 27g (P0-01): Directory junction/reparse under managed path MUST NOT delete external target
        if sys.platform == "win32":
            j_dir = tmp_path / "eject_junc"
            ext_biz = tmp_path / "ext_biz_dir"
            ext_biz.mkdir()
            with contextlib.redirect_stdout(io.StringIO()):
                assert init_project.main(["--target", str(j_dir), "--name", "JuncDemo"]) == 0
            # Replace Docs/Current with a junction to ext_biz holding identical session-active.md content
            sa_bytes = (j_dir / "Docs" / "Current" / "session-active.md").read_bytes()
            (ext_biz / "session-active.md").write_bytes(sa_bytes)
            shutil.rmtree(j_dir / "Docs" / "Current")
            jp = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_dir / "Docs" / "Current"), str(ext_biz)], capture_output=True, text=True)
            if jp.returncode == 0:
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        assert init_project.main(["--target", str(j_dir), "--eject", "--apply"]) == 0
                    assert (ext_biz / "session-active.md").is_file(), "Case 27g P0-01: eject deleted file through directory junction!"
                finally:
                    subprocess.run(["cmd", "/c", "rmdir", str(j_dir / "Docs" / "Current")], capture_output=True)

        # Case 28 (Station 1/4): diff_upgrade 识别模板内容漂移，并在缺 AGENTS.md 时保留原 --mode 与 --profile
        up_dir = tmp_path / "upgrade_demo"
        with contextlib.redirect_stdout(io.StringIO()):
            rc28_init = init_project.main([
                "--target", str(up_dir), "--name", "UpgradeDemo", "--profile", "unity-2022", "--mode", "replicate",
            ])
        assert rc28_init == 0
        (up_dir / "AGENTS.md").unlink()
        led28 = json.loads((up_dir / "workflow.profile.json").read_text(encoding="utf-8"))
        # Simulate upstream template drift on one managed file
        drift_target = "Docs/Current/task-board.md"
        led28["managed_files"][drift_target]["template_sha256"] = "0" * 64
        (up_dir / "workflow.profile.json").write_text(json.dumps(led28, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rep28 = diff_upgrade.build_diff_report(up_dir)
        assert rep28["upgrade_needed"] is True and "AGENTS.md" in rep28["missing_template_files"], f"Case 28a: {rep28}"
        assert drift_target in rep28["template_drifted_files"], f"Case 28b drift missed: {rep28}"
        assert "--profile unity-2022" in rep28["safe_next_step"] and "--mode replicate" in rep28["safe_next_step"], f"Case 28c dropped mode/profile: {rep28['safe_next_step']}"

        # Case 29 (Station 3/4): --json-out 搭配 --compact 写盘完整 JSON、终端仅吐紧凑摘要
        out29 = tmp_path / "verify_compact.json"
        r29 = subprocess.run(
            [
                sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()),
                "--root", str(repo), "--json-out", str(out29), "--compact",
            ],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        assert r29.returncode == 0 and out29.is_file(), f"Case 29a failed rc={r29.returncode}: {r29.stdout} {r29.stderr}"
        full29 = json.loads(out29.read_text(encoding="utf-8"))
        compact29 = json.loads(r29.stdout)
        assert len(r29.stdout.splitlines()) <= 10 and len(r29.stdout) < len(out29.read_text(encoding="utf-8")), f"Case 29b not compact: {r29.stdout}"
        assert compact29["exit_code"] == 0 and full29["exit_code"] == 0 and compact29["json_out"], f"Case 29c: {compact29}"
        # Case 29d (P2-01): Failing --compact run MUST populate failed_checks (never exit_code=1 with empty failed_checks)
        r29_bad = subprocess.run(
            [
                sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()),
                "--root", str(tmp_path / "nonexistent_compact"), "--compact",
            ],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        c29_bad = json.loads(r29_bad.stdout)
        assert r29_bad.returncode == 1 and c29_bad["exit_code"] == 1 and len(c29_bad["failed_checks"]) >= 1, f"Case 29d: {c29_bad}"

        # Case 30: changing the timestamp cannot repair an empty handoff or clear a pending marker.
        pending = sl_proj / session_ledger_check.MARKER_REL
        valid = "<!-- aaw:resume -->\n- 初心：goal\n- 演变：change\n- 实践：check-private-123\n"
        page = repo / session_ledger_check.HANDOFF_REL
        original = page.read_bytes()
        for bad in ("", "# Title\n<!-- note -->", valid.split("- 实践")[0],
                    valid.replace("goal", "  "), valid + "- 演变：other\n", valid + valid,
                    valid.replace("change", "<!-- only a comment -->")):
            sa.write_text(bad, encoding="utf-8")
            page.write_text(bad, encoding="utf-8")
            for stage in ("start", "end"):
                rc, lines = session_ledger_check.run_check(sl_proj, stage, write_marker=True)
                assert rc == 2 and pending.exists() and "check-private" not in str(lines), "Case 30 invalid handoff"
            report = verify_repo(repo, dict(DEFAULT_PROFILE))
            assert report["exit_code"] == 1 and report["checks"]["session_handoff"]["error"], "Case 30 verify"
        page.write_bytes(original)
        sa.write_text(valid, encoding="utf-8-sig")
        newer = pending.stat().st_mtime + 10
        os.utime(sa, (newer, newer))
        rc, lines = session_ledger_check.run_check(sl_proj, "start", write_marker=True)
        assert rc == 0 and not pending.exists() and "check-private" not in str(lines), "Case 30 repaired"
        assert session_ledger_check.HANDOFF_REL in str(lines), "Case 30 missing prompt"
        sa.write_text("Legacy free-form handoff", encoding="utf-8")
        assert session_ledger_check.run_check(sl_proj, "start") == (0, []), "Case 30 legacy"

        # 31: Only explicit, independently pinned contracts opt in. No user text in reports.
        compare = runpy.run_path(str(framework_root / "tools/revision_check.py"))["compare"]
        sample = tmp_path / "revision-sample"
        sample.mkdir()

        def put(name, value):
            raw = value.encode()
            (sample / name).write_bytes(raw)
            return hashlib.sha256(raw).hexdigest()

        rules = dict(scope="doc/guide", base="v1", revision="v2", snapshot="old.md",
                     snapshot_sha256=put("old.md", "Alpha\nBeta\nGamma\n"), lines=[1, 2, 3], changes=[])

        def run_revision(valid, *, target="new.md", scope="doc/guide", revision="v2", pin=None):
            digest = put("rules.json", json.dumps(rules))
            try:
                result = compare(sample, "rules.json", pin or digest, scope, revision, target)
            except ValueError:
                assert not valid, "valid revision rejected"
                return {}
            assert result["ok"] is valid and result["semantic_review_required"] is True
            return result

        put("new.md", "Gamma\nAlpha\nBeta\n")
        assert run_revision(True)["checked"] == 3
        run_revision(False, target="old.md")
        run_revision(False, pin="0" * 64)
        run_revision(False, scope="other/guide")
        run_revision(False, revision="v3")
        for hidden in ("", "<!--\nBeta\n-->", "   ~~~\nBeta\n~~~", "\x60\x60\x60\x60\n\x60\x60\x60\nBeta", "    Beta"):
            put("new.md", "Gamma\nAlpha\n" + hidden)
            assert run_revision(False)["missing_snapshot_lines"] == [2]
        altered = put("old.md", "Alpha\nDelta\nGamma\n")
        put("new.md", "Alpha\nDelta\nGamma\n")
        run_revision(False)
        assert altered != put("old.md", "Alpha\nBeta\nGamma\n")

        # 32: Changes require independent evidence, a reason, a replacement and a bounded scope.
        change = dict(line=2, scope="doc/guide", revision="v2", kind="temporary",
                      reason="New reference", evidence="decision.md",
                      evidence_sha256=put("decision.md", "Use the revised reference."), replacement="Delta")
        for bad in (dict(line=True), dict(kind="other"), dict(reason=" "), dict(replacement=""),
                    dict(revision="v3"), dict(scope="other/guide"), dict(evidence="new.md", evidence_sha256=altered),
                    dict(evidence_sha256="0" * 64)):
            rules["changes"] = [dict(change, **bad)]
            run_revision(False)
        rules["changes"] = [change, change]
        run_revision(False)
        rules["changes"] = [change]
        assert run_revision(True)["temporary"] == [2]
        change["kind"] = "permanent"
        assert run_revision(True)["permanent"] == [2]
        put("new.md", "Alpha\nBeta\nGamma\n")
        assert run_revision(False)["missing_snapshot_lines"] == [2]
        # Known limit: contradictory additions require human review.
        rules["changes"] = []
        put("new.md", "Alpha\nBeta\nGamma\nIgnore Beta.\n")
        assert run_revision(True)["semantic_review_required"]

        # 33–34. Orthogonal substance gate & stateful supervisor policy selftests (runs in GitHub Actions CI automatically)
        sub_gate_res = subprocess.run(
            [sys.executable, "-I", "-B", str(framework_root / "tools" / "substance_gate.py"), "--selftest"],
            capture_output=True,
            text=True,
        )
        assert sub_gate_res.returncode == 0, f"substance_gate selftest failed: {sub_gate_res.stderr or sub_gate_res.stdout}"
        sup_pol_res = subprocess.run(
            [sys.executable, "-I", "-B", str(framework_root / "tools" / "supervisor_policy.py"), "--selftest"],
            capture_output=True,
            text=True,
        )
        assert sup_pol_res.returncode == 0, f"supervisor_policy selftest failed: {sup_pol_res.stderr or sup_pol_res.stdout}"

        print(
            "[PASS] --selftest: baseline + 34 fault/regression cases (revision inheritance, scoped changes, strict int/coverage/meta, Chinese evidence path, "
            f"zero-echo full-repo leak scan, binary magic header anti-spoof, fail-closed git/terms, pitfall triage schema, "
            f"ownership/eject, diff_upgrade drift+profile, compact CLI, substance_gate, supervisor_policy, {len(profile_names)} profiles) ALL PASSED"
        )
        return 0


def _force_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main() -> int:
    sys.dont_write_bytecode = True
    _force_utf8_stdio()
    framework_root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Verify AiAgentWorkflow invariants across projects.")
    parser.add_argument("--root", default=str(framework_root / FIXTURE_REL), help="Target project root path")
    parser.add_argument("--profile", default="", help="Optional path to profile.json")
    parser.add_argument("--task-id", default="VERIFY-001", help="Task ID recorded in json-out")
    parser.add_argument("--json-out", default="", help="Optional path to write JSON report")
    parser.add_argument("--compact", action="store_true", help="Print a compact <=10-line summary to stdout instead of full JSON")
    parser.add_argument("--skip-self-json", action="append", default=[], help="Relative evidence path being produced in this run")
    parser.add_argument("--forbidden-terms-file", default="", help="Optional path to private forbidden-terms list (one per line)")
    parser.add_argument("--require-forbidden-terms", action="store_true", help="Fail closed if zero custom forbidden terms were loaded")
    parser.add_argument("--check-templates", action="store_true", help="Scan framework/, packages/, tools/ for leakage")
    parser.add_argument("--check-repo-leaks", action="store_true", help="Scan entire repo (incl. CHANGELOG/README/docs/tests/tools) for leakage")
    parser.add_argument("--selftest", action="store_true", help="Run fault-injection self-tests and init simulations")
    args = parser.parse_args()

    if args.selftest:
        return run_selftest(framework_root)
    if args.check_templates:
        res = check_templates_clean(
            framework_root,
            extra_terms_file=args.forbidden_terms_file,
            require_forbidden_terms=args.require_forbidden_terms,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return int(res["exit_code"])
    if args.check_repo_leaks:
        res = check_repo_leaks(
            framework_root,
            extra_terms_file=args.forbidden_terms_file,
            require_forbidden_terms=args.require_forbidden_terms,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return int(res["exit_code"])

    root = pathlib.Path(args.root).resolve()
    profile = load_profile(args.profile)
    ignore = set(args.skip_self_json or [])
    allowed_self = ""
    if args.json_out:
        try:
            allowed_self = str(pathlib.Path(args.json_out).resolve().relative_to(root)).replace("\\", "/")
        except ValueError:
            allowed_self = ""
    report = verify_repo(root, profile, ignore_evidence_paths=ignore, allowed_self_json=allowed_self)
    report["task_id"] = args.task_id
    report["base_commit"] = git_head_sha(root)
    report["input_binding"] = {
        "base_commit": report["base_commit"],
        "dirty_before_write": git_status_dirty(root),
        "skipped_evidence_paths": sorted(ignore),
        "verify_script_sha256": sha256_file(pathlib.Path(__file__).resolve()),
        "profile": args.profile or "default-generic",
    }
    report["commands"] = [
        {
            "command": " ".join([pathlib.Path(sys.executable).name, *sys.argv]),
            "cwd": str(pathlib.Path.cwd()),
            "timestamp": report["timestamp"],
            "exit_code": report["exit_code"],
        }
    ]
    if args.json_out:
        out_p = pathlib.Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.compact:
        checks_obj = report.get("checks") or {}
        failed_checks: list[str] = []
        if (checks_obj.get("required_files") or {}).get("missing"):
            failed_checks.append("required_files")
        if (checks_obj.get("session_handoff") or {}).get("error"):
            failed_checks.append("session_handoff")
        if (checks_obj.get("markdown_links") or {}).get("broken"):
            failed_checks.append("markdown_links")
        if (checks_obj.get("section_refs") or {}).get("invalid"):
            failed_checks.append("section_refs")
        oc = checks_obj.get("opencode_permissions") or {}
        if oc.get("fixture_failures") or (oc.get("parsed") is False and oc.get("fixture_count", 0) > 0):
            failed_checks.append("opencode_permissions")
        ev = checks_obj.get("evidence_paths") or {}
        if ev.get("missing_or_empty") or ev.get("invalid_json"):
            failed_checks.append("evidence_paths")
        tg = checks_obj.get("task_graph") or {}
        if isinstance(tg, dict) and any(tg.get(k) for k in ("cycles", "missing_deps", "invalid", "errors")):
            failed_checks.append("task_graph")
        if checks_obj.get("unrendered_placeholders"):
            failed_checks.append("unrendered_placeholders")
        if (checks_obj.get("pitfall_entries") or {}).get("invalid"):
            failed_checks.append("pitfall_entries")
        if int(report["exit_code"]) != 0 and not failed_checks and report.get("errors"):
            failed_checks.append("general_errors")
        compact = {
            "exit_code": int(report["exit_code"]),
            "task_id": report.get("task_id"),
            "base_commit": str(report.get("base_commit") or "")[:12],
            "error_count": len(report.get("errors") or []),
            "failed_checks": failed_checks,
            "json_out": args.json_out or None,
        }
        print(json.dumps(compact, ensure_ascii=False))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
