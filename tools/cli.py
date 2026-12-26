#!/usr/bin/env python3
"""AiAgentWorkflow 统一 CLI 入口（`aaw` / `python -m tools.cli`）。

用法：
  aaw init   [init_project.py 参数...]
  aaw verify [verify_workflow.py 参数...]
  aaw ledger [session_ledger_check.py 参数...]
  aaw wiki-profile [project_profiler.py 参数...]
  aaw wiki-audit   [wiki_audit.py 参数...]
  aaw --version
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

FRAMEWORK_ROOT = pathlib.Path(__file__).resolve().parent.parent

COMMANDS: dict[str, tuple[str, str]] = {
    "init": ("tools/init_project.py", "初始化目标项目工作流骨架（含冲突保护）"),
    "verify": ("tools/verify_workflow.py", "运行机器门禁校验、模板泄漏扫描或 --selftest"),
    "ledger": ("tools/session_ledger_check.py", "运行会话首尾防漏档检查器"),
    "delta": ("tools/delta_heading_check.py", "运行零填表方案防缩水差集检查器"),
    "substance": ("tools/substance_gate.py", "运行双轴正交实质真身门禁（防形式门禁空壳化）"),
    "supervisor": ("tools/supervisor_policy.py", "运行多项目有状态总控控制环策略引擎或 --selftest"),
    "diff-upgrade": ("tools/diff_upgrade.py", "只读比对下游项目与母版的版本及缺失模板差异"),
    "wiki-profile": ("packages/wiki-framework/tools/project_profiler.py", "只读探测目标项目画像并推荐 Wiki 档位"),
    "wiki-audit": ("packages/wiki-framework/tools/wiki_audit.py", "审计目标项目 Docs/wiki/ 结构、死链与源码行号"),
}


def read_version() -> str:
    vf = FRAMEWORK_ROOT / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "0.0.0"


def print_help() -> None:
    print(f"AiAgentWorkflow CLI (aaw) v{read_version()}\n")
    print("用法: aaw <subcommand> [args...]\n")
    print("子命令:")
    for name, (_, desc) in COMMANDS.items():
        print(f"  {name:<14} {desc}")
    print("\n示例:")
    print("  aaw verify --selftest")
    print("  aaw init --target /path/to/project --name MyApp --profile generic --dry-run")
    print("  aaw ledger --root /path/to/project --start")


def _force_utf8_stdio() -> None:
    """Avoid UnicodeEncodeError on legacy consoles (e.g. Windows cp1252) when printing Chinese help."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print_help()
        return 0
    if args[0] in ("-V", "--version"):
        print(f"AiAgentWorkflow {read_version()}")
        return 0

    cmd, rest = args[0], args[1:]
    if cmd not in COMMANDS:
        print(f"[aaw] 未知子命令: {cmd!r}。运行 `aaw --help` 查看可用子命令。", file=sys.stderr)
        return 2

    script_rel, _ = COMMANDS[cmd]
    script_path = FRAMEWORK_ROOT / script_rel
    if not script_path.exists():
        print(f"[aaw] 找不到脚本: {script_path}", file=sys.stderr)
        return 1

    child_env = dict(os.environ)
    child_env["PYTHONIOENCODING"] = "utf-8:replace"
    child_env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run([sys.executable, "-B", str(script_path), *rest], env=child_env)
    return int(proc.returncode)


if __name__ == "__main__":
    sys.exit(main())
