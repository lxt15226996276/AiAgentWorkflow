#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""project_profiler.py — 只读项目画像探测器（Wiki Framework 第一步）。

用法：
  python packages/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT> [--json-out report.json]

功能：
  1. 只读扫描目标项目目录（自动排除常见构建产物/缓存/第三方目录）；
  2. 统计自有源码语言分布、文件数、检测引擎/框架特征与已有 Docs/Wiki 状态；
  3. 自动推荐 Wiki 档位（skip / light / standard / full）与建议裁剪的分层/章节，
     避免对空仓强建空 Wiki，也避免对小型原型套用重型双端模板。
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import sys
from collections import Counter
from typing import Any

IGNORE_DIRS = {
    ".git",
    ".svn",
    ".hg",
    ".vs",
    ".vscode",
    ".idea",
    ".obsidian",
    "Library",
    "Temp",
    "Obj",
    "obj",
    "bin",
    "Build",
    "Builds",
    "Logs",
    "UserSettings",
    "MemoryCaptures",
    "node_modules",
    "dist",
    "__pycache__",
    ".venv",
    "venv",
    "target",
    "thirdparty",
    "ThirdParty",
    "Plugins",
}

EXT_LANG = {
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C/C++ Header",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".py": "Python",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".lua": "Lua",
    ".shader": "Shader",
    ".hlsl": "Shader",
    ".glsl": "Shader",
    ".proto": "Protobuf",
    ".nani": "Naninovel",
}

DOC_EXTS = {".md", ".rst", ".txt", ".adoc"}


def detect_stack(root: pathlib.Path, lang_counts: Counter[str]) -> dict[str, Any]:
    markers: list[str] = []
    if (root / "ProjectSettings" / "ProjectVersion.txt").exists():
        ver_text = (root / "ProjectSettings" / "ProjectVersion.txt").read_text(encoding="utf-8", errors="ignore")
        first_line = ver_text.splitlines()[0].strip() if ver_text.splitlines() else "Unity"
        markers.append(f"Unity ({first_line})")
    if (root / "project.config.json").exists() and (root / "game.json").exists():
        markers.append("WeChat MiniGame")
    if (root / "package.json").exists():
        markers.append("Node/Web")
    if (root / "Cargo.toml").exists():
        markers.append("Rust")
    if (root / "go.mod").exists():
        markers.append("Go")
    if (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        markers.append("Python")

    has_server = any(
        (root / name).is_dir()
        for name in ("Server", "server", "Backend", "backend", "Services", "services")
    )
    has_client = any(
        (root / name).is_dir()
        for name in ("Assets", "Client", "client", "Frontend", "frontend", "h5", "js", "src")
    )
    return {
        "markers": markers or (["Generic"] if lang_counts else ["Empty/Docs-only"]),
        "has_client": has_client,
        "has_server": has_server,
    }


def classify_material(source_count: int, doc_count: int) -> str:
    if source_count == 0 and doc_count > 0:
        return "docs_only"
    if source_count == 0 and doc_count == 0:
        return "empty"
    if source_count < 10:
        return "small_code"
    return "code"


def recommend_tier(source_count: int, mode_hint: str | None, doc_count: int = 0) -> tuple[str, str]:
    if mode_hint == "learning" and source_count < 80:
        return "skip", "学习/练习型项目且源码规模较小，保持轻量进度表即可，无需重型代码 Wiki。"
    if source_count == 0 and doc_count > 0:
        return "skip", f"纯文档/知识仓（0 个源码文件，{doc_count} 个文档文件），不强建代码 Wiki；如需目录索引请走文档治理而非代码分层。"
    if source_count == 0:
        return "skip", "空仓（0 个源码与文档文件），不强建空 Wiki。"
    if source_count < 10:
        return "skip", f"极小代码仓（仅 {source_count} 个源码文件），不强建重型代码 Wiki，建议随模块落地渐进沉淀。"
    if source_count <= 80:
        return "light", "中小型代码库（10–80 文件），推荐轻量 Wiki（总览 + 架构/模块 + 关键链路 + 开发指南 + 事实校正）。"
    if source_count <= 400:
        return "standard", "中型存量项目（81–400 文件），推荐标准 Obsidian Wiki + wiki_audit.py 源码锚点审计。"
    return "full", "大型存量项目（>400 文件），推荐全量 Wiki + 10-脚本分层索引（CSV + 混合类解剖）+ 事实校正层。"


def profile_project(root: pathlib.Path) -> dict[str, Any]:
    lang_counts: Counter[str] = Counter()
    doc_files_total = 0
    top_dirs: list[str] = []
    if root.exists():
        top_dirs = sorted(
            d.name for d in root.iterdir() if d.is_dir() and not d.name.startswith(".") and d.name not in IGNORE_DIRS
        )

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
        for fn in filenames:
            ext = pathlib.Path(fn).suffix.lower()
            lang = EXT_LANG.get(ext)
            if lang:
                lang_counts[lang] += 1
            elif ext in DOC_EXTS:
                doc_files_total += 1

    total_sources = sum(lang_counts.values())
    material_type = classify_material(total_sources, doc_files_total)
    stack = detect_stack(root, lang_counts)

    mode_hint = None
    wf_profile = root / "workflow.profile.json"
    if wf_profile.exists():
        try:
            mode_hint = json.loads(wf_profile.read_text(encoding="utf-8")).get("mode")
        except Exception:
            pass

    existing_wiki_candidates = [
        rel
        for rel in ("Docs/wiki/00-总览.md", "Docs/wiki/README.md")
        if (root / rel).exists()
    ]
    tier, reason = recommend_tier(total_sources, mode_hint, doc_files_total)

    recommended_sections = []
    if tier != "skip":
        recommended_sections = [
            "00-总览.md",
            "01-快速开始/",
            "02-架构/",
            "03-客户端模块/" if stack["has_server"] else "03-核心模块/",
        ]
        if stack["has_server"]:
            recommended_sections.append("04-服务端模块/")
        recommended_sections.extend(["05-调用链路/", "06-开发指南/", "07-维护/已核验事实与历史纠正.md"])
        if tier == "full":
            recommended_sections.append("10-脚本分层/")

    return {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "root": str(root),
        "workflow_mode_hint": mode_hint,
        "material_type": material_type,
        "top_dirs": top_dirs,
        "stack": stack,
        "source_files_total": total_sources,
        "doc_files_total": doc_files_total,
        "languages": dict(lang_counts.most_common()),
        "existing_wiki": existing_wiki_candidates,
        "recommended_wiki_tier": tier,
        "reason": reason,
        "recommended_sections": recommended_sections,
        "default_wiki_root": str(root / "Docs" / "wiki"),
    }


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main() -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="AiAgentWorkflow Wiki Framework 项目画像探测器")
    parser.add_argument("--root", default=".", help="目标项目根目录")
    parser.add_argument("--json-out", help="可选：将画像 JSON 写入文件")
    args = parser.parse_args()

    root = pathlib.Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 1

    report = profile_project(root)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json_out:
        out = pathlib.Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
