# AiAgentWorkflow

[简体中文](README.md) | **English**

> A portable, machine-verifiable collaboration workflow framework for multi-AI coding clients (Claude Code, Codex, OpenCode, Cursor, Gemini CLI, Antigravity, Zed, GitHub Copilot), built for solo developers and small engineering teams (1–10 people).

---

## What It Solves

Using multiple AI coding agents on a real codebase quickly hits four recurring failure modes:

1. **Context loss & prompt bloat**: New sessions start blank; dumping everything into one instruction file bloats it past readability.
2. **"Should work" false completions**: Agents report tasks done from static reading alone, without reproducible commands, exit codes, or saved evidence.
3. **Client rule fragmentation**: Switching tools means maintaining conflicting rule files—or worse, editing the wrong repository root.
4. **Apology without evolution**: The same mistake happens again in the next session because nothing turned the lesson into an automated gate.

`AiAgentWorkflow` combines a **single source of truth (`AGENTS.md`)**, a **structured living-docs handoff system (`Docs/`)**, **project & stack presets (`Modes × Profiles`)**, and **standalone Python verification gates (`tools/`)** so every agent session follows one contract: verify identity, load state, scope by risk, verify with evidence, and leave a machine-checkable handoff.

**Design Principles**:

- **Single source of truth**: All rules live in `AGENTS.md`. Client-specific files (`CLAUDE.md`, `GEMINI.md`, `.cursor/rules/`, etc.) are 5–10 line pointers.
- **Zero business coupling**: Framework templates stay engine- and domain-agnostic; stack specifics live in `framework/profiles/`.
- **Progressive weight**: Choose the lightest `Mode` that fits (minimal skeleton for learning repos; full Wiki + ledger hooks for brownfield codebases).
- **Gates vs. evidence separation**: Keep what was checked (`G0–G5`) distinct from how trustworthy the proof is (`E0–E4`).
- **Evolution unit = automated gate**: Recurring pitfalls become negative test cases in `tools/verify_workflow.py --selftest`.

---

## Key Features

| Feature | Description |
|---|---|
| **Multi-client entry pointers** | One `AGENTS.md` plus thin pointers for 8 clients—no duplicated rules |
| **One-command initializer** | `tools/init_project.py` renders templates, injects stack permission guards, and refuses to overwrite existing files (exit code 2) |
| **S / M / L task grading** | Risk- and contract-based grading: fast lane for small fixes, plans + task cards for medium/large work |
| **Project fingerprint** | `Docs/Current/project-fingerprint.md` checks stable project ID + stack signature (safe across clones/worktrees) |
| **Contractual handoff & archiving** | `session-active.md` stays compact; completed shifts archive to `IterationLogs/` and `Archive/` |
| **Mode × Profile presets** | 4 modes (`learning`, `prototype`, `replicate`, `brownfield`) × 4 stack profiles (`generic`, `unity-2022`, `web-minigame`, `learning-minimal`) |
| **Machine gate + fault-injection self-test** | `tools/verify_workflow.py` validates required files, relative links, `AGENTS.md §x.y` refs, permission globs, evidence JSON, and task-board DAG dependencies, backed by 25 `--selftest` cases |
| **Session ledger guard** | `tools/session_ledger_check.py` compares source mtimes against handoff docs to catch forgotten updates |
| **Adaptive Wiki sub-framework** | `packages/wiki-framework/` profiles repository scale (`skip`/`light`/`standard`/`full`), generates Obsidian Wikis, and audits source line anchors |

---

## Supported Clients

| Client | Entry File in Target Project | Skill Discovery Path |
|---|---|---|
| **Codex** | `AGENTS.md` | `.agents/skills/` |
| **OpenCode** | `AGENTS.md` + `opencode.jsonc` | `.opencode/skills/` |
| **Claude Code** | `CLAUDE.md` (pointer) | `.claude/skills/` |
| **Cursor** | `.cursor/rules/000-global-constraints.mdc` + `.cursorrules` | `.cursor/skills/` |
| **Gemini CLI / Antigravity** | `GEMINI.md` / `AGENTS.md` | `.agents/skills/` |
| **Zed** | `.rules` (pointer) | — |
| **GitHub Copilot** | `.github/copilot-instructions.md` (pointer) | — |

---

## Repository Layout

```text
AiAgentWorkflow/
├── README.md / README.en.md          # Documentation (ZH / EN)
├── VERSION / pyproject.toml          # Semantic version (0.4.3) & optional `aaw` CLI install
├── LICENSE / NOTICE / CHANGELOG.md / CONTRIBUTING.md
├── .github/workflows/ci.yml          # GitHub Actions CI (Ubuntu + Windows)
├── docs/
│   ├── bootstrap.md                  # Step-by-step adoption guide (human & AI)
│   └── concepts.md                   # Glossary: 6 layers, 3 loops, S/M/L, G0–G5, E0–E4
├── framework/
│   ├── project-template/             # Mirrors target project root layout 1:1
│   ├── skills/                       # Reusable skills (agent-workflow, project-wiki-forge)
│   ├── modes/                        # Project modes (learning / prototype / replicate / brownfield)
│   ├── profiles/                     # Stack profiles (generic / unity-2022 / web-minigame / learning-minimal)
│   └── constraints/                  # Domain-agnostic engineering constraint packs
├── packages/
│   └── wiki-framework/               # Standalone adaptive Wiki profiler & auditor
├── tools/
│   ├── cli.py                        # Unified `aaw` CLI (`init` / `verify` / `ledger` / `wiki-*`)
│   ├── init_project.py               # Safe project initializer
│   ├── verify_workflow.py            # Machine gate & self-test runner
│   └── session_ledger_check.py       # Session start/end ledger drift checker
└── tests/
    └── fixtures/pass-minimal/        # Minimal passing project fixture
```

---

## Quick Start

### 1. Run the framework self-test

```bash
git clone https://github.com/lxt15226996276/AiAgentWorkflow.git
cd AiAgentWorkflow
python tools/verify_workflow.py --selftest

# Optional: install the zero-dependency `aaw` CLI globally
pip install -e .
aaw verify --selftest
```

### 2. Initialize a target project

Preview first with `--dry-run`, then write (existing files are never overwritten by default):

```bash
python tools/init_project.py \
  --target /path/to/YourProject \
  --name "YourProject" \
  --profile generic \
  --mode brownfield \
  --dry-run

python tools/init_project.py \
  --target /path/to/YourProject \
  --name "YourProject" \
  --profile generic \
  --mode brownfield \
  --codex-skill-dir
```

### 3. Run the initial verification gate

Fill remaining `{{...}}` placeholders in `AGENTS.md` (use `#待确认` / TBD for unknowns), then record the bootstrap evidence:

```bash
python tools/verify_workflow.py \
  --root /path/to/YourProject \
  --profile /path/to/YourProject/workflow.profile.json \
  --task-id BOOTSTRAP-001 \
  --skip-self-json Docs/Current/evidence/bootstrap/verify.json \
  --json-out /path/to/YourProject/Docs/Current/evidence/bootstrap/verify.json

python tools/verify_workflow.py \
  --root /path/to/YourProject \
  --profile /path/to/YourProject/workflow.profile.json
```

---

## Extending the Framework

- **Add a stack profile**: Create `framework/profiles/<stack>/profile.json` (`name` must match the folder name) and `README.md`. Both `init_project.py` and `verify_workflow.py --selftest` automatically pick up new profiles and test them end-to-end.
- **Add a mode or constraint pack**: Add a Markdown file under `framework/modes/` or `framework/constraints/` and register it in the local `README.md`.
- **Add a skill**: Place `SKILL.md` (and `NOTICE` if adapted from upstream) under `framework/skills/<name>/`, then install via `--skill <name>`.
- **Turn a pitfall into a gate**: Add the check and a matching fault-injection case to `tools/verify_workflow.py`, then verify:

```bash
python tools/verify_workflow.py --check-templates
python tools/verify_workflow.py --check-repo-leaks
python tools/verify_workflow.py --selftest
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the multi-project feedback loop and [`CHANGELOG.md`](CHANGELOG.md) for v0.2.x → v0.3.0 migration steps.

---

## Honest Gate Boundaries

`tools/verify_workflow.py` **verifies**: required files, zero broken relative Markdown links (including local skills), `AGENTS.md §x.y` section references, `opencode.jsonc` parsing and wildcard permission regressions, evidence JSON schema & `exit_code == 0`, task-board `depends_on` DAG validity (no ghost/cyclic deps), zero business-term leakage in `framework/` & `packages/`, and end-to-end profile initialization.

It **does not replace**: real compiler builds (G0), runtime smoke/E2E tests (G3/G4), lock contention tests, or live client auto-loading checks.

---

*AiAgentWorkflow `v0.4.3` · MIT License · Last updated: 2026-12-21*
