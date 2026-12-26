"""Zero-form Markdown structural & content delta check against unapproved spec shrinkage.

Compares a revised specification or plan against an earlier baseline without requiring
hand-authored line-number JSON manifests:
- Detects silent heading drops (including single-heading plans), table primary-key drops,
  or >=30% body content shrinkage.
- Tolerates pure heading renames when section count and >=85% body length are preserved.
- Honors explicit removal rationale (`REMOVED Requirements` / `经用户同意舍弃`) or direct
  targeted user deletion prompts (`--user-prompt "把第三章删掉"`).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

REMOVAL_ACK_RE = re.compile(
    r"(?:REMOVED\s*Requirements?|approved[-_ ]removal|explicitly\s+removed|经用户同意(?:移除|删除|舍弃)|显式(?:舍弃|移除)|【舍弃】)",
    re.I,
)
USER_TARGETED_DROP_RE = re.compile(
    r"(?:(?:把|将)?[^，。！？\n]{1,26}(?:那一?(?:章|节|段|条|项|部分|表格?|模块)|第[一二三四五六七八九十\d]+[章节段条项行])\s*(?:先)?(?:删掉|删除|砍掉|去掉|移除|不要了))"
    r"|(?:(?:删掉|删除|砍掉|去掉|移除)\s*(?:第[一二三四五六七八九十\d]+[章节段条项行]|[^，。！？\n]{1,22}(?:章节|那一节|表格|部分|模块)))",
    re.I,
)


def extract_structure(text: str) -> dict:
    headings: list[str] = []
    table_keys: list[str] = []
    in_fence = False
    clean = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    body_chars = len(re.sub(r"\s+", "", clean))
    for raw in clean.splitlines():
        s = raw.strip()
        if re.match(r"^(`{3,}|~{3,})", s):
            in_fence = not in_fence
            continue
        if in_fence or not s:
            continue
        m = re.match(r"^(#{1,4})\s+(.+)$", s)
        if m:
            headings.append(re.sub(r"\s+", " ", m.group(2)).strip())
            continue
        if s.startswith("|") and s.count("|") >= 2:
            first = [c.strip() for c in s.strip("|").split("|")][0]
            if first and not re.fullmatch(r"[-: ]+", first):
                table_keys.append(first)
    return {"headings": headings, "table_keys": table_keys, "body_chars": body_chars}


def compare_docs(before_text: str, after_text: str, note: str = "", user_prompt: str = "") -> dict:
    b = extract_structure(before_text)
    a = extract_structure(after_text)
    dropped_h = [h for h in b["headings"] if h not in a["headings"] and h not in after_text]
    dropped_k = [k for k in b["table_keys"] if k not in a["table_keys"] and k not in after_text]
    ack = bool(
        REMOVAL_ACK_RE.search(after_text)
        or REMOVAL_ACK_RE.search(note)
        or USER_TARGETED_DROP_RE.search(user_prompt)
    )
    old_chars, cur_chars = b["body_chars"], a["body_chars"]
    pure_rename = len(a["headings"]) >= len(b["headings"]) and len(b["headings"]) >= 1 and cur_chars >= int(old_chars * 0.85)
    h_shrunk = (not pure_rename) and (
        (len(b["headings"]) >= 3 and len(dropped_h) >= 2)
        or (len(b["headings"]) >= 2 and len(dropped_h) >= 1 and len(a["headings"]) < len(b["headings"]))
        or (len(b["headings"]) >= 1 and len(a["headings"]) == 0 and len(dropped_h) >= 1)
    )
    k_shrunk = len(b["table_keys"]) >= 4 and len(dropped_k) >= max(2, int(len(b["table_keys"]) * 0.25))
    char_shrunk = old_chars >= 180 and cur_chars <= int(old_chars * 0.70)
    shrunk = h_shrunk or k_shrunk or char_shrunk
    return {
        "ok": (not shrunk) or ack,
        "acknowledged_removal": ack,
        "dropped_headings": dropped_h,
        "dropped_table_keys": dropped_k,
        "before_chars": old_chars,
        "after_chars": cur_chars,
    }


def run_selftest() -> int:
    v1 = "# Plan\n## A\n" + ("详细设计约束与验收指标。" * 18) + "\n## B\n细节B\n## C\n| K1 | v |\n| K2 | v |\n| K3 | v |\n| K4 | v |\n"
    v2_bad = "# Plan\n## A\n只剩一行\n"
    assert compare_docs(v1, v2_bad)["ok"] is False
    assert compare_docs(v1, v2_bad, note="REMOVED Requirements: B, C per user ruling")["ok"] is True
    assert compare_docs(v1, v2_bad, user_prompt="把第三章砍掉")["ok"] is True
    assert compare_docs(v1, v1.replace("## B", "## B_Renamed"))["ok"] is True
    print("[PASS] delta_heading_check --selftest: 4/4 cases passed")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--before", type=Path)
    p.add_argument("--after", type=Path)
    p.add_argument("--note", default="")
    p.add_argument("--user-prompt", default="")
    args = p.parse_args()
    if args.selftest:
        return run_selftest()
    if not args.before or not args.after:
        p.error("--before and --after required unless --selftest")
    rep = compare_docs(
        args.before.read_text(encoding="utf-8-sig"),
        args.after.read_text(encoding="utf-8-sig"),
        args.note,
        args.user_prompt,
    )
    print(json.dumps(rep, ensure_ascii=False))
    return 0 if rep["ok"] else 1


