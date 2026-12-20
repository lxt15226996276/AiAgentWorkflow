#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wiki_audit — Obsidian Wiki 结构与源码锚点审计（只读、可复用）

检查：frontmatter/tags、死链、孤页、总览登记、相关笔记、代码围栏、待确认项、H1 数量、
      源码路径存在性、行号越界。

用法：
  python wiki_audit.py --wiki-root <Wiki> [--project-root <Repo>] [--json out.json] [--strict]
  python wiki_audit.py --json out.json          # 读取脚本同目录 wiki_audit_config.json

配置（可选，脚本同目录 wiki_audit_config.json）：
{
  "wiki_root": "D:/path/to/Project_Docs",
  "project_root": "D:/path/to/Project",
  "aliases": {
    "MsgHandler.cs": "GameLogic_MsgHandler.cs"
  }
}

约定：
  - wiki_root 默认 = 脚本所在目录的上两级（适用于 <Wiki>/09-维护/tools/）。
  - project_root 未配置时，跳过源码锚点检查，summary.source_check = "skipped"。
  - --strict 时，死链/孤页/未登记/缺标签/围栏/源码缺失/行号越界 任一非 0 → exit 1。
  - 裸文件名只在“带行号”时校验；同名多份跳过，避免误判。
"""

import argparse
import difflib
import json
import os
import re
import sys
from collections import Counter, defaultdict

SOURCE_REF_RE = re.compile(
    r"(?<![\w/])((?:Assets|Client|Server|src|app|packages|js|h5|tools)/[A-Za-z0-9_./\-]+?\."
    r"(?:csproj|proto|cpp|hpp|cc|cs|cmd|bat|sln|json|asset|xml|ini|txt|c|h|js|ts|tsx|py|go|rs))"
    r"(?::(\d+)(?:-(\d+))?)?"
)
# 裸文件名只查“带行号”的锚点，避免把正文里的类名/占位名当路径
BARE_REF_RE = re.compile(
    r"(?<![\w/\-])([A-Za-z_][\w\-]*\.(?:csproj|proto|cpp|hpp|cc|cs|cmd|bat|c|h))"
    r":(\d+)(?:-(\d+))?"
)
DEFAULT_EXTENSIONS = (".cs", ".cpp", ".h", ".hpp", ".cc", ".c", ".proto",
                      ".csproj", ".sln", ".bat", ".cmd", ".xml", ".ini",
                      ".json", ".asset", ".js", ".ts", ".tsx", ".py", ".go", ".rs")

ROOT = ""
PROJECT_ROOT = None
BARE_ALIASES = {}


def load_config(args):
    """CLI > wiki_audit_config.json > 默认推断。"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cfg_path = os.path.join(script_dir, "wiki_audit_config.json")
    cfg = {}
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding="utf-8-sig") as f:
            cfg = json.load(f)

    wiki_root = args.wiki_root or cfg.get("wiki_root")
    if not wiki_root:
        # <Wiki>/09-维护/tools/wiki_audit.py -> <Wiki>
        wiki_root = os.path.dirname(os.path.dirname(script_dir))

    project_root = args.project_root or cfg.get("project_root") or os.environ.get("WIKI_PROJECT_ROOT")
    if project_root:
        project_root = os.path.abspath(project_root)
    else:
        project_root = None

    aliases = dict(cfg.get("aliases") or {})
    if args.aliases:
        with open(args.aliases, encoding="utf-8-sig") as f:
            aliases.update(json.load(f))
    aliases = {str(k).lower(): str(v) for k, v in aliases.items()}

    return os.path.abspath(wiki_root), project_root, aliases


def strip_fences(text):
    return re.sub(r"```.*?```", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def read_source(path):
    """读取源码/配置，兼容 UTF-16 / GBK；行号校验只关心换行数。"""
    with open(path, "rb") as f:
        b = f.read()
    if b[:2] == b"\xff\xfe":
        return b[2:].decode("utf-16-le", errors="replace")
    if b[:2] == b"\xfe\xff":
        return b[2:].decode("utf-16-be", errors="replace")
    if b[:3] == b"\xef\xbb\xbf":
        return b[3:].decode("utf-8", errors="replace")
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("gb18030", errors="replace")


def resolve_source(ref):
    if ref.startswith("Assets/"):
        # Unity 常见两种：<Repo>/Client/Assets 或 <Repo>/Assets
        for base in (os.path.join(PROJECT_ROOT, "Client"), PROJECT_ROOT):
            p = os.path.join(base, ref.replace("/", os.sep))
            if os.path.exists(p):
                return p
        return os.path.join(PROJECT_ROOT, "Client", ref.replace("/", os.sep))
    return os.path.join(PROJECT_ROOT, ref.replace("/", os.sep))


def parse_frontmatter(text):
    if not text.startswith("---"):
        return None
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return None
    body = m.group(1)
    tags = []
    tm = re.search(r"(?m)^tags:\s*\n((?:\s*-\s*.+\n?)+)", body)
    if tm:
        tags = [x.strip().lstrip("-").strip() for x in tm.group(1).splitlines() if x.strip()]
    else:
        tm = re.search(r"(?m)^tags:\s*\[(.*?)\]", body)
        if tm:
            tags = [x.strip().strip("'\"") for x in tm.group(1).split(",") if x.strip()]
    return {"tags": tags, "created": bool(re.search(r"(?m)^created:\s*\S+", body)), "raw": body}


def main():
    global ROOT, PROJECT_ROOT, BARE_ALIASES

    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    ap = argparse.ArgumentParser(description="Obsidian Wiki 结构与源码锚点审计（只读）")
    ap.add_argument("--wiki-root", help="Wiki 根目录（含 00-总览.md）")
    ap.add_argument("--project-root", help="源码仓库根目录；不传则跳过源码锚点")
    ap.add_argument("--aliases", help="别名 JSON（文件名 -> 实际文件名）")
    ap.add_argument("--json", help="输出 JSON 路径")
    ap.add_argument("--strict", action="store_true", help="有问题时 exit 1（适合 CI/门禁）")
    args = ap.parse_args()

    ROOT, PROJECT_ROOT, BARE_ALIASES = load_config(args)
    if not os.path.isdir(ROOT):
        print(f"ERROR: wiki_root 不存在：{ROOT}", file=sys.stderr)
        return 2
    if PROJECT_ROOT and not os.path.isdir(PROJECT_ROOT):
        print(f"WARN: project_root 不存在，跳过源码锚点：{PROJECT_ROOT}", file=sys.stderr)
        PROJECT_ROOT = None

    files = []
    for dp, _, fs in os.walk(ROOT):
        if ".obsidian" in dp or "_backup" in dp or "_evidence" in dp:
            continue
        for f in fs:
            if f.endswith(".md"):
                files.append(os.path.join(dp, f))

    source_index = {}
    if PROJECT_ROOT:
        for dp, dns, fns in os.walk(PROJECT_ROOT):
            dns[:] = [d for d in dns if d.lower() not in
                      ("library", "temp", "obj", ".git", ".vs", "ipch", "build",
                       "node_modules", "dist", "bin", "release", "debug")]
            for f in fns:
                if f.lower().endswith(DEFAULT_EXTENSIONS):
                    source_index.setdefault(f.lower(), []).append(os.path.join(dp, f))

    names = {os.path.splitext(os.path.basename(p))[0]: p for p in files}
    link_targets = []
    fence_errors = []
    missing_fm = []
    missing_tags = []
    related_lt2 = []
    h1_multi = []
    pending = Counter()
    source_ref_count = 0
    source_missing = []
    source_bad_lines = []

    for p in files:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        clean = strip_fences(text)

        # 源码锚点：完整路径
        seen_src = set()
        if PROJECT_ROOT:
            for sm in SOURCE_REF_RE.finditer(text):
                ref, start_s, end_s = sm.group(1), sm.group(2), sm.group(3)
                if any(x in ref for x in ("...", "*", "?", "<", ">")) or "xxx" in ref.lower():
                    continue
                key = (ref, start_s, end_s)
                if key in seen_src:
                    continue
                seen_src.add(key)
                source_ref_count += 1
                src_path = resolve_source(ref)
                if not os.path.exists(src_path):
                    source_missing.append({"page": rel, "ref": ref})
                    continue
                if not start_s:
                    continue
                try:
                    total = len(read_source(src_path).splitlines())
                except Exception as e:
                    source_bad_lines.append({"page": rel, "ref": ref, "error": str(e)})
                    continue
                start = int(start_s)
                end = int(end_s or start)
                if start < 1 or end < start or end > total:
                    source_bad_lines.append({
                        "page": rel, "ref": ref, "start": start, "end": end, "file_lines": total,
                    })

            # 裸文件名（只在带行号时校验；同名多份则跳过）
            for bm in BARE_REF_RE.finditer(text):
                ref, start_s, end_s = bm.group(1), bm.group(2), bm.group(3)
                if "xxx" in ref.lower():
                    continue
                key = (ref, start_s, end_s)
                if key in seen_src:
                    continue
                seen_src.add(key)
                alias = BARE_ALIASES.get(ref.lower())
                cands = source_index.get((alias or ref).lower(), [])
                if len(cands) != 1:
                    if not cands:
                        close = difflib.get_close_matches(ref.lower(), source_index.keys(), n=1, cutoff=0.82)
                        source_missing.append({
                            "page": rel, "ref": ref,
                            "suggestion": close[0] if close else None,
                        })
                    continue
                source_ref_count += 1
                src_path = cands[0]
                try:
                    total = len(read_source(src_path).splitlines())
                except Exception as e:
                    source_bad_lines.append({"page": rel, "ref": ref, "error": str(e)})
                    continue
                start = int(start_s)
                end = int(end_s or start)
                if start < 1 or end < start or end > total:
                    source_bad_lines.append({
                        "page": rel, "ref": ref, "start": start, "end": end, "file_lines": total,
                    })

        fences = len(re.findall(r"(?m)^```", text))
        if fences % 2:
            fence_errors.append(rel)
        fm = parse_frontmatter(text)
        if not fm:
            missing_fm.append(rel)
        else:
            tags = fm["tags"]
            if not any(t.startswith("类型/") for t in tags) or not any(t.startswith("系统/") for t in tags):
                missing_tags.append({"file": rel, "tags": tags})
        h1 = len(re.findall(r"(?m)^# ", clean))
        if h1 > 1:
            h1_multi.append({"file": rel, "h1": h1})
        rm = re.search(r"(?ms)^## 相关笔记\s*$(.*?)(?=^## |\Z)", clean)
        rel_count = len(re.findall(r"\[\[[^\]]+\]\]", rm.group(1))) if rm else 0
        if rm and rel_count < 2:
            related_lt2.append({"file": rel, "links": rel_count})
        if "#待确认" in clean:
            pending[rel] = clean.count("#待确认")
        for m in re.finditer(r"\[\[([^\]]+)\]\]", clean):
            raw = m.group(1)
            target = raw.split("|")[0].split("#")[0].strip().split("/")[-1]
            if target:
                link_targets.append((rel, target))

    dead = [(src, t) for src, t in link_targets if t not in names]
    backlinks = defaultdict(int)
    for src, t in link_targets:
        if t in names:
            backlinks[t] += 1
    orphans = [rel for name, rel in names.items() if backlinks.get(name, 0) == 0 and name != "00-总览"]

    overview_path = os.path.join(ROOT, "00-总览.md")
    if os.path.exists(overview_path):
        with open(overview_path, encoding="utf-8") as f:
            overview = f.read()
    else:
        overview = ""
    ov_links = {m.group(1).split("|")[0].split("#")[0].strip().split("/")[-1]
                for m in re.finditer(r"\[\[([^\]]+)\]\]", strip_fences(overview))}
    not_in_overview = [rel for name, rel in names.items()
                       if name not in ov_links and name != "00-总览"]

    total_lines = 0
    for p in files:
        with open(p, encoding="utf-8", errors="replace") as f:
            total_lines += sum(1 for _ in f)

    source_check = "ok" if PROJECT_ROOT else "skipped"
    summary = {
        "root": ROOT,
        "wiki_root": ROOT,
        "project_root": PROJECT_ROOT or "",
        "source_check": source_check,
        "md_files": len(files),
        "md_lines": total_lines,
        "wikilinks": len(link_targets),
        "dead_links": len(dead),
        "orphans": len(orphans),
        "not_in_overview": len(not_in_overview),
        "missing_frontmatter": len(missing_fm),
        "missing_required_tags": len(missing_tags),
        "related_notes_lt2": len(related_lt2),
        "fence_errors": len(fence_errors),
        "multi_h1": len(h1_multi),
        "pages_with_pending": len(pending),
        "pending_total": sum(pending.values()),
        "source_refs": source_ref_count,
        "source_refs_missing": len(source_missing),
        "source_refs_bad_lines": len(source_bad_lines),
    }
    data = {
        "summary": summary,
        "dead_links": dead,
        "orphans": orphans,
        "not_in_overview": not_in_overview,
        "missing_frontmatter": missing_fm,
        "missing_required_tags": missing_tags,
        "related_notes_lt2": related_lt2,
        "fence_errors": fence_errors,
        "multi_h1": h1_multi,
        "pending": dict(pending),
        "source_refs_missing": source_missing,
        "source_refs_bad_lines": source_bad_lines,
    }

    print("Wiki 结构审计")
    for k, v in summary.items():
        if k not in ("root",):
            print(f"  {k}: {v}")
    if dead:
        print("\n死链：")
        for src, t in dead[:20]:
            print(f"  {src} -> {t}")
    if not_in_overview:
        print("\n未在总览登记：")
        for x in not_in_overview[:20]:
            print("  ", x)
    if missing_tags:
        print("\n缺 类型/ 或 系统/ 标签：")
        for x in missing_tags[:10]:
            print("  ", x["file"], x["tags"])
    if related_lt2:
        print("\n相关笔记少于 2 条：")
        for x in related_lt2[:10]:
            print("  ", x)
    if source_missing:
        print("\n源码锚点缺文件：")
        for x in source_missing[:20]:
            hint = f"（最接近：{x['suggestion']}）" if x.get("suggestion") else ""
            print(f"  {x['page']} -> {x['ref']}{hint}")
    if source_bad_lines:
        print("\n源码锚点行号越界：")
        for x in source_bad_lines[:20]:
            print(f"  {x['page']} -> {x['ref']} ({x.get('start')}-{x.get('end')} / {x.get('file_lines')})")

    if args.json:
        parent = os.path.dirname(os.path.abspath(args.json))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"\nJSON: {args.json}")

    if args.strict:
        bad = (len(dead) + len(orphans) + len(not_in_overview) +
               len(missing_fm) + len(missing_tags) + len(fence_errors) +
               len(source_missing) + len(source_bad_lines))
        return 1 if bad else 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
