# TWO — Claude entry point

This file is a navigation adapter, not a separate policy or permission grant.

At each task, resume, c/ok or handoff, explicitly read the current main AGENTS.md and apply the shared procedure in .agents/skills/two-session-bootstrap/SKILL.md from the same live main revision. A local checkout or cached conversation is not proof of current authority. Use current branch-specific instructions only where compatible with live authority.

Sync receipt: Claude Code runs `tools/production_qa/two_session_sync.py --hook` on startup/resume/clear/compact (`.claude/settings.json`). Where hooks do not run (claude.ai chat, other clouds), run `python3 -I tools/production_qa/two_session_sync.py [--owner-pr N] [--check-active WORKFLOW@REF]` yourself. It reuses the existing authority checker, caches by main SHA and is read-only: `AUTHORITY_UNVERIFIED` blocks affected protected writes only. Short commands c/ok/qa/sync/status are defined in AGENTS.md "Production-First v6.0 §2"; qa never edits sources.

Claude Code: use qualified tools and available skills/hooks only within the assigned scope. Claude chat: retrieve the same files through an authorized connection or request a fresh task-scoped receipt; do not claim terminal, MCP, subagent or hook execution without evidence. Do not wait for a named AI if safe independent work is eligible. Character assignment and protected writer transfer remain governed by current main. No new API keys, charges or unqualified execution.

For an explicitly scoped task, continue actual reversible work, test it, and record a compact handoff on the existing owner PR. Formal adoption and other protected changes retain their current gates.
