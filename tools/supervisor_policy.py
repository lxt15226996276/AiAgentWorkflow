#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stateful Multi-Project Supervisor Control-Loop Policy Engine (`supervisor_policy.py`).

Encodes four deterministic multi-project orchestration invariants distilled from production postmortems:
1. Control/Data Plane Anti-Self-Reference: supervisor prompts containing example tags like
   `[BLOCKED_NEED_HUMAN]` or quota keywords MUST NEVER self-lock when `author_role != "agent"`.
2. Liveness State-Machine Rescue (Lamport Safety vs Liveness): detects silent `interrupted` / `failed`
   thread states and unanswered dispatches within 45s without waiting for long idle timers, while
   staying silent when the host network is offline.
3. Workspace Fingerprint Anti-Spin: halts automatic re-prompting after N consecutive nudges produce
   zero git/artifact fingerprint changes, preventing runaway token burn.
4. Host RAM Budget & Time-Sliced Heavy-Editor Slot: gates lightweight daemons vs single/dual heavy
   game engine editors against available physical RAM.

Zero third-party dependencies; cp1252-safe stdout for Windows & CI environments.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Sequence

TRANSIENT_NET_ERR_RE = re.compile(
    r"network issue connecting to the server|connection error|stream disconnected|"
    r"ETIMEDOUT|ECONNRESET|EAI_AGAIN|ENOTFOUND|fetch failed|socket hang up|"
    r"temporarily unavailable|502 Bad Gateway|503 Service Unavailable|504 Gateway Timeout|"
    r"modelUnavailable|Failed to connect to API",
    re.IGNORECASE,
)

QUOTA_EXHAUSTED_RE = re.compile(
    r"quota exceeded|insufficient_quota|usage_limit_reached|rate_limit_reached|"
    r"Resource has been exhausted|You've hit your usage limit",
    re.IGNORECASE,
)

HUMAN_BLOCKER_RE = re.compile(r"\[BLOCKED_NEED_HUMAN\]")

DEFAULT_POLICY = {
    "unanswered_heal_seconds": 45,
    "idle_advance_seconds": 180,
    "net_retry_cooldown_seconds": 90,
    "max_net_retries_per_seq": 4,
    "max_advances_per_hour": 12,
    "max_no_progress_advances": 3,
    "min_ram_free_gb_light": 1.2,
    "min_ram_free_gb_heavy_single": 1.8,
    "min_ram_free_gb_heavy_dual": 6.5,
    "heavy_slot_slice_minutes": 45,
}


def decide_channel_action(
    *,
    mode: str = "auto_advance",
    network_online: bool = True,
    quota_exhausted: bool = False,
    relay_paused: bool = False,
    any_agent_running: bool = False,
    interrupted_agents: Sequence[str] = (),
    last_seq: int = 0,
    last_author_role: str = "agent",
    last_text: str = "",
    idle_seconds: int = 0,
    workspace_fingerprint: str = "",
    last_fingerprint: str = "",
    no_progress_count: int = 0,
    recent_advance_count_1h: int = 0,
    retry_count_for_seq: int = 0,
    seconds_since_last_retry: int = 999999,
    wake_targets: Sequence[str] = ("lead",),
    policy: dict | None = None,
) -> dict:
    """Pure deterministic state-machine transition for a supervised multi-agent channel."""
    cfg = {**DEFAULT_POLICY, **(policy or {})}
    is_agent_reply = str(last_author_role or "").lower() == "agent"

    if not network_online:
        return {"action": "WAIT_NETWORK_OFFLINE", "reason": "network_offline"}
    if quota_exhausted:
        return {"action": "STOP_QUOTA_EXHAUSTED", "reason": "quota_circuit_broken"}
    if relay_paused or mode == "paused":
        return {"action": "SKIP_PAUSED", "reason": "channel_paused"}
    if any_agent_running:
        return {"action": "WAIT_AGENT_RUNNING", "reason": "agent_currently_running"}

    if is_agent_reply and QUOTA_EXHAUSTED_RE.search(last_text or ""):
        return {"action": "TRIP_QUOTA_BREAKER", "reason": f"seq_{last_seq}_quota_exhausted"}

    # 1. Explicit transient network/service drop in latest message
    if last_seq > 0 and TRANSIENT_NET_ERR_RE.search(last_text or ""):
        if retry_count_for_seq >= cfg["max_net_retries_per_seq"]:
            return {"action": "SKIP_NET_RETRY_MAXED", "reason": f"seq_{last_seq}_max_retries"}
        if seconds_since_last_retry < cfg["net_retry_cooldown_seconds"]:
            return {"action": "WAIT_NET_RETRY_COOLDOWN", "reason": f"seq_{last_seq}_cooldown"}
        return {"action": "HEAL_NETWORK_DROP", "targets": list(wake_targets), "reason": "transient_error_text"}

    if mode != "auto_advance":
        return {"action": "HEALTHY_WATCH_ONLY", "reason": "watch_only_mode"}

    # 2. Fast liveness rescue: host restart / silent `interrupted` turn / unanswered supervisor dispatch
    unanswered_dispatch = last_seq > 0 and not is_agent_reply
    if (unanswered_dispatch or len(interrupted_agents) > 0) and idle_seconds >= cfg["unanswered_heal_seconds"]:
        if retry_count_for_seq < cfg["max_net_retries_per_seq"] and (
            seconds_since_last_retry >= cfg["net_retry_cooldown_seconds"]
        ):
            targets = list(interrupted_agents) if interrupted_agents else list(wake_targets)
            return {
                "action": "HEAL_INTERRUPTED_TURN",
                "targets": targets,
                "reason": "interrupted_agent_state" if interrupted_agents else "unanswered_supervisor_dispatch",
            }

    # 3. Control/Data Plane anti-self-reference: ONLY honour blocker tags emitted by an agent reply
    if is_agent_reply and HUMAN_BLOCKER_RE.search(last_text or ""):
        return {"action": "PAUSED_NEED_HUMAN", "reason": "agent_declared_human_blocker"}

    if idle_seconds < cfg["idle_advance_seconds"]:
        return {"action": "WAIT_IDLE_THRESHOLD", "reason": "below_idle_threshold"}

    if recent_advance_count_1h >= cfg["max_advances_per_hour"]:
        return {"action": "WAIT_HOURLY_BUDGET", "reason": "hourly_advance_cap"}

    next_no_progress = no_progress_count
    if last_fingerprint and workspace_fingerprint:
        if last_fingerprint == workspace_fingerprint:
            next_no_progress += 1
        else:
            next_no_progress = 0

    if next_no_progress >= cfg["max_no_progress_advances"]:
        return {
            "action": "PAUSED_NO_PROGRESS",
            "no_progress_count": next_no_progress,
            "reason": "workspace_fingerprint_unchanged",
        }

    return {
        "action": "AUTO_ADVANCE_NEXT",
        "targets": list(wake_targets),
        "no_progress_count": next_no_progress,
        "reason": "idle_ready_for_next_slice",
    }


def plan_heavy_editor_slot(
    *,
    ram_free_gb: float,
    running_projects: Sequence[str],
    candidate_projects: Sequence[str],
    current_owner: str | None,
    held_minutes: float,
    owner_channel_idle: bool,
    policy: dict | None = None,
) -> dict:
    """Memory-gated single/dual heavy editor slot allocator (prevents multi-project OOM)."""
    cfg = {**DEFAULT_POLICY, **(policy or {})}
    active = list(running_projects)
    candidates = [p for p in candidate_projects if p]

    if not candidates:
        return {"decision": "NO_CANDIDATES", "target": None}

    if len(active) == 0:
        if ram_free_gb < cfg["min_ram_free_gb_heavy_single"]:
            return {"decision": "DEFER_LOW_RAM", "target": None, "ram_free_gb": ram_free_gb}
        chosen = current_owner if current_owner in candidates else candidates[0]
        return {"decision": "START_PRIMARY_SLOT", "target": chosen}

    if len(active) == 1:
        held_proj = active[0]
        others = [c for c in candidates if c != held_proj]
        if not others:
            return {"decision": "KEEP_CURRENT_SLOT", "target": held_proj}
        if ram_free_gb >= cfg["min_ram_free_gb_heavy_dual"]:
            return {"decision": "ALLOW_DUAL_OPEN", "target": others[0]}
        if held_minutes >= cfg["heavy_slot_slice_minutes"] and owner_channel_idle:
            return {"decision": "ROTATE_SLOT", "close_project": held_proj, "next_owner": others[0]}
        return {"decision": "KEEP_CURRENT_SLOT", "target": held_proj}

    return {"decision": "SLOTS_FULL", "active": active}


def run_selftest() -> int:
    # 1. Offline network suppresses noisy retries
    r1 = decide_channel_action(
        network_online=False,
        last_seq=10,
        last_text="There was a network issue connecting to the server",
        idle_seconds=600,
    )
    assert r1["action"] == "WAIT_NETWORK_OFFLINE"

    # 2. Control/Data plane anti-self-reference: supervisor prompt mentioning [BLOCKED_NEED_HUMAN] must NOT self-lock
    r2 = decide_channel_action(
        last_seq=20,
        last_author_role="supervisor",
        last_text="Continue next task (only mark [BLOCKED_NEED_HUMAN] on real hardware block).",
        idle_seconds=60,
        wake_targets=("reviewer", "lead"),
    )
    assert r2["action"] == "HEAL_INTERRUPTED_TURN", f"must rescue unanswered dispatch, got {r2}"
    assert r2["targets"] == ["reviewer", "lead"]

    # 3. Genuine agent-emitted [BLOCKED_NEED_HUMAN] MUST pause
    r3 = decide_channel_action(
        last_seq=21,
        last_author_role="agent",
        last_text="Missing hardware dongle: [BLOCKED_NEED_HUMAN]",
        idle_seconds=300,
    )
    assert r3["action"] == "PAUSED_NEED_HUMAN"

    # 4. Silent Host restart (`interrupted_agents` non-empty, no error text in chat) rescued at >=45s
    r4 = decide_channel_action(
        last_seq=22,
        last_author_role="agent",
        last_text="Assigned implementation slice to @lead",
        interrupted_agents=("lead",),
        idle_seconds=50,
    )
    assert r4["action"] == "HEAL_INTERRUPTED_TURN" and r4["targets"] == ["lead"]

    # 5. Anti-spin guard stops re-prompting when workspace fingerprint fails to advance 3 times
    r5 = decide_channel_action(
        last_seq=30,
        last_author_role="agent",
        last_text="Waiting for next instruction.",
        idle_seconds=400,
        workspace_fingerprint="sha1|clean|1000",
        last_fingerprint="sha1|clean|1000",
        no_progress_count=2,
    )
    assert r5["action"] == "PAUSED_NO_PROGRESS"

    # 6. Quota circuit breaker trips on agent quota exhaustion report
    r6 = decide_channel_action(
        last_seq=31,
        last_author_role="agent",
        last_text="Error: You've hit your usage limit",
        idle_seconds=200,
    )
    assert r6["action"] == "TRIP_QUOTA_BREAKER"

    # 7. Memory-gated slot allocator prevents 16GB OOM and rotates slice cleanly when idle
    s_defer = plan_heavy_editor_slot(
        ram_free_gb=1.1,
        running_projects=[],
        candidate_projects=["proj_a", "proj_b"],
        current_owner="proj_a",
        held_minutes=0,
        owner_channel_idle=True,
    )
    assert s_defer["decision"] == "DEFER_LOW_RAM"

    s_rot = plan_heavy_editor_slot(
        ram_free_gb=3.0,
        running_projects=["proj_a"],
        candidate_projects=["proj_a", "proj_b"],
        current_owner="proj_a",
        held_minutes=48,
        owner_channel_idle=True,
    )
    assert s_rot["decision"] == "ROTATE_SLOT" and s_rot["next_owner"] == "proj_b"

    # 8. CLI subprocess exit code verification
    p = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--selftest-child"],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stderr + p.stdout

    print(json.dumps({"selftest": "PASS", "cases": 8}, ensure_ascii=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Stateful multi-project supervisor policy engine (liveness rescue, anti-self-lock, RAM slot)."
    )
    ap.add_argument("--selftest", action="store_true", help="Run built-in deterministic state-machine self-tests")
    ap.add_argument("--selftest-child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--evaluate-json", default=None, help="Evaluate a JSON state payload and print transition JSON")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.selftest_child:
        res = decide_channel_action(last_seq=1, last_author_role="agent", last_text="ok", idle_seconds=200)
        assert res["action"] == "AUTO_ADVANCE_NEXT"
        return 0
    if args.selftest:
        return run_selftest()
    if args.evaluate_json:
        payload = json.loads(args.evaluate_json)
        out = decide_channel_action(**payload)
        print(json.dumps(out, indent=2, ensure_ascii=True))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
