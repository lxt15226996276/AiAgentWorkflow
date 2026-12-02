#!/usr/bin/env python3
"""StationKeeperWorkflow 通用工作流机器门禁脚本。

检查项（只声明自己真正能检查的内容）：
1. 必需工作流文件存在性（支持通过 `--profile` 注入特定技术栈的文件列表）；
2. Markdown 内部相对链接 0 断链（含本地 `SKILL.md`）；
3. `AGENTS.md §x(.y)?` 章节语义引用存在性；
4. `opencode.jsonc` 解析与基于 OpenCode v2.4.2 路径子集的正则护栏回归；
5. 任务清单中引用的 `Docs/Current/evidence/...` 存在且 JSON 结果通过结构与 `exit_code == 0` 校验；
6. `--check-templates`：检查框架自身的 `templates/` 与 `skills/` 无业务/个人路径泄漏，且 `templates/opencode.jsonc` 可解析；
7. `--selftest`：在隔离副本上对 `fixtures/pass-minimal` 与 `templates/` 做故障注入反证，验证检查器必须报红。
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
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
        ".opencode/skills/station-keeper-workflow/SKILL.md",
        ".opencode/skills/station-keeper-workflow/NOTICE",
        "Docs/README.md",
        "Docs/Architecture/00-station-keeper-system.md",
        "Docs/Architecture/project-conventions.md",
        "Docs/Current/project-fingerprint.md",
        "Docs/Current/session-active.md",
        "Docs/Current/task-board.md",
        "Docs/Current/pitfall-log.md",
        "Docs/Current/evidence/README.md",
    ],
    "task_board_file": "Docs/Current/task-board.md",
    "skill_md": ".opencode/skills/station-keeper-workflow/SKILL.md",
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

FORBIDDEN_TEMPLATE_TERMS = [
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "4.6.9",
    "D:\\C_Storage",
    "[REDACTED-PRIVATE-TERM]",
    "D:\\SofatWare",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "lxt15226996276",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
    "[REDACTED-PRIVATE-TERM]",
]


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


def validate_evidence_json(path: pathlib.Path) -> list[str]:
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
    if data.get("exit_code") != 0:
        issues.append(f"{path.name}: exit_code is {data.get('exit_code')!r}, expected 0")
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
            if item.get("exit_code") != 0:
                issues.append(f"{path.name}: commands[{idx}].exit_code={item.get('exit_code')!r}")
    return issues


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


def verify_repo(
    root: pathlib.Path,
    profile: dict[str, Any],
    ignore_evidence_paths: set[str] | None = None,
    check_evidence_json: bool = True,
) -> dict[str, Any]:
    errors: list[str] = []
    ignore_ev = ignore_evidence_paths or set()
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
    md_files = list(root.glob("*.md")) + list((root / "Docs").rglob("*.md"))
    skill_rel = profile.get("skill_md", ".opencode/skills/station-keeper-workflow/SKILL.md")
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
            if not (md.parent / hp).resolve().exists():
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
        ev_re = re.compile(r"Docs/Current/evidence/[A-Za-z0-9._/-]+")
        for m in ev_re.finditer(task_file.read_text(encoding="utf-8")):
            rel_ev = m.group(0).rstrip(".,)")
            if "<" in rel_ev or rel_ev in seen or rel_ev in ignore_ev:
                continue
            seen.add(rel_ev)
            ev_checked.append(rel_ev)
            target = root / rel_ev
            if not target.exists() or (target.is_file() and target.stat().st_size == 0):
                ev_missing.append(rel_ev)
            elif check_evidence_json and target.is_file() and target.suffix == ".json":
                ev_invalid_json.extend(validate_evidence_json(target))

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

    return {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "root": str(root),
        "profile": profile.get("name", "generic"),
        "evidence_level": "E2",
        "exit_code": 0 if not errors else 1,
        "checks": {
            "required_files": {"total": len(req_files), "missing": missing_files, "details": file_status},
            "markdown_links": {"checked": checked_links, "broken": broken_links},
            "section_refs": {"agents_sections": sorted(agents_sections), "checked": checked_sec_refs, "invalid": bad_section_refs},
            "opencode_permissions": {"parsed": oc_parsed, "fixture_count": len(perm_fixtures), "fixture_failures": perm_failures},
            "evidence_paths": {"checked": ev_checked, "missing_or_empty": ev_missing, "invalid_json": ev_invalid_json},
        },
        "errors": errors,
    }


def check_templates_clean(framework_root: pathlib.Path) -> dict[str, Any]:
    """校验框架仓自身的 templates/、skills/、modes/、constraints/、profiles/ 无特定业务项目泄漏，且 templates/opencode.jsonc 可解析。"""
    leaks: list[dict[str, str]] = []
    scan_dirs = [
        framework_root / "templates",
        framework_root / "skills",
        framework_root / "modes",
        framework_root / "constraints",
        framework_root / "profiles",
        framework_root / "wiki-framework",
    ]
    checked_files = 0
    for d in scan_dirs:
        if not d.exists():
            continue
        for f in d.rglob("*"):
            if not f.is_file():
                continue
            checked_files += 1
            text = f.read_text(encoding="utf-8")
            rel = str(f.relative_to(framework_root)).replace("\\", "/")
            for term in FORBIDDEN_TEMPLATE_TERMS:
                if term.lower() in text.lower():
                    leaks.append({"file": rel, "term": term})

    oc_tpl = framework_root / "templates/opencode.jsonc"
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
        "template_leaks": leaks,
        "templates_opencode_jsonc_valid": oc_ok,
        "templates_opencode_jsonc_error": oc_err,
    }


def run_selftest(framework_root: pathlib.Path) -> int:
    """对 fixtures/pass-minimal 与 templates 注入 6 类故障，确认全部报红。"""
    fixture_src = framework_root / "fixtures/pass-minimal"
    if not fixture_src.exists():
        print("[FAIL] Missing fixtures/pass-minimal", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="skw_selftest_") as tmp:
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
        p_skill = repo / ".opencode/skills/station-keeper-workflow/SKILL.md"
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

        # Case 6: templates 注入业务词泄漏（必须被 check_templates_clean 拦截）
        fw_copy = tmp_path / "fw"
        shutil.copytree(framework_root / "templates", fw_copy / "templates")
        shutil.copytree(framework_root / "skills", fw_copy / "skills")
        r6_clean = check_templates_clean(fw_copy)
        assert r6_clean["exit_code"] == 0, f"Clean template scan failed: {r6_clean}"
        p_tpl = fw_copy / "templates/AGENTS.md"
        p_tpl.write_text(p_tpl.read_text(encoding="utf-8") + "\n[REDACTED-PRIVATE-TERM] leak\n", encoding="utf-8")
        r6_leak = check_templates_clean(fw_copy)
        assert r6_leak["exit_code"] == 1 and r6_leak["template_leaks"], f"Case 6 failed: {r6_leak}"

        # Case 7: 未在任务清单登记的孤立空 evidence JSON 也必须被拦截
        dangling = repo / "Docs/Current/evidence/unregistered/verify.json"
        dangling.parent.mkdir(parents=True, exist_ok=True)
        dangling.write_text("{}", encoding="utf-8")
        r7 = verify_repo(repo, dict(DEFAULT_PROFILE))
        shutil.rmtree(dangling.parent)
        assert r7["exit_code"] == 1 and r7["checks"]["evidence_paths"]["invalid_json"], f"Case 7 failed: {r7}"

        # Case 8: 模拟用 BOOTSTRAP + templates + unity-2022 profile 初始化全新 Unity 项目并校验通过
        u_proj = tmp_path / "unity_bootstrapped"
        shutil.copytree(framework_root / "templates/Docs", u_proj / "Docs")
        for ptr, dst in [
            ("templates/AGENTS.md", "AGENTS.md"),
            ("templates/pointers/CLAUDE.md", "CLAUDE.md"),
            ("templates/pointers/GEMINI.md", "GEMINI.md"),
            ("templates/pointers/.cursorrules", ".cursorrules"),
            ("templates/pointers/.rules", ".rules"),
            ("templates/pointers/000-global-constraints.mdc", ".cursor/rules/000-global-constraints.mdc"),
            ("templates/pointers/copilot-instructions.md", ".github/copilot-instructions.md"),
        ]:
            (u_proj / dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(framework_root / ptr, u_proj / dst)
        shutil.copytree(framework_root / "skills/station-keeper-workflow", u_proj / ".opencode/skills/station-keeper-workflow")
        # 写入 unity-2022 profile 要求的缓存目录拦截规则与 bootstrap 证据
        oc_tpl = json.loads(strip_jsonc_comments((framework_root / "templates/opencode.jsonc").read_text(encoding="utf-8")))
        for d in ["Library", "Temp", "obj", "Logs", "UserSettings"]:
            oc_tpl["permissions"].insert(0, {"action": "edit", "resource": f"*/{d}/*", "effect": "deny"})
            oc_tpl["permissions"].insert(0, {"action": "edit", "resource": f"{d}/*", "effect": "deny"})
        (u_proj / "opencode.jsonc").write_text(json.dumps(oc_tpl, ensure_ascii=False, indent=2), encoding="utf-8")
        boot_ev = u_proj / "Docs/Current/evidence/bootstrap"
        boot_ev.mkdir(parents=True, exist_ok=True)
        (boot_ev / "README.md").write_text("# Bootstrap\n", encoding="utf-8")
        (boot_ev / "verify.json").write_text(json.dumps({
            "task_id": "BOOTSTRAP-001",
            "timestamp": "2026-12-02T11:30:00+08:00",
            "evidence_level": "E2",
            "exit_code": 0,
            "commands": [{"command": "verify_workflow.py", "cwd": str(u_proj), "exit_code": 0}],
        }), encoding="utf-8")
        u_prof = load_profile(str(framework_root / "profiles/unity-2022/profile.json"))
        r8 = verify_repo(u_proj, u_prof)
        assert r8["exit_code"] == 0, f"Case 8 (unity-2022 bootstrap simulation) failed: {r8}"

        print("[PASS] --selftest: baseline PASS + 7 negative fault injections + unity-2022 bootstrap simulation ALL PASSED")
        return 0


def main() -> int:
    framework_root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Verify StationKeeperWorkflow invariants across projects.")
    parser.add_argument("--root", default=str(framework_root / "fixtures/pass-minimal"), help="Target project root path")
    parser.add_argument("--profile", default="", help="Optional path to profile.json")
    parser.add_argument("--task-id", default="VERIFY-001", help="Task ID recorded in json-out")
    parser.add_argument("--json-out", default="", help="Optional path to write JSON report")
    parser.add_argument("--skip-self-json", action="append", default=[], help="Relative evidence path being produced in this run")
    parser.add_argument("--check-templates", action="store_true", help="Scan StationKeeperWorkflow templates/ and skills/ for business leakage")
    parser.add_argument("--selftest", action="store_true", help="Run baseline + 6 negative fault-injection self-tests")
    args = parser.parse_args()

    if args.selftest:
        return run_selftest(framework_root)
    if args.check_templates:
        res = check_templates_clean(framework_root)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return int(res["exit_code"])

    root = pathlib.Path(args.root).resolve()
    profile = load_profile(args.profile)
    ignore = set(args.skip_self_json or [])
    report = verify_repo(root, profile, ignore_evidence_paths=ignore)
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

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
