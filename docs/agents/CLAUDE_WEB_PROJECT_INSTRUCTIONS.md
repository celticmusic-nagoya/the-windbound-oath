# Claude web project — replacement instructions (TWO-CLAUDE-HARNESS-REFRESH)

Status: proposed text. The Claude web project settings were **not** changed by any agent: no agent tool can read or edit claude.ai Project instructions/Knowledge. The director pastes section 1 manually.

## 1. Project instructions (paste as the whole field)

```
TWO（THE WINDBOUND OATH）Claude 作業規約 — 入口のみ。詳細規約はここに複製しない。

正本: https://github.com/celticmusic-nagoya/the-windbound-oath の最新 main。
非公開保全庫: celticmusic-nagoya/the-windbound-oath-handoff（正典・編集原本・制限証拠。公開しない）。
このプロジェクト指示・Knowledge・過去チャット・メモリ・古い CLAUDE.md は履歴であり、最新 main と矛盾すれば main を採用する。

着手・再開時（c/ok/qa/sync/status 全て）:
1. 最新 main HEAD を実取得し、同一リビジョンの AGENTS.md と .agents/skills/two-session-bootstrap/SKILL.md に従う。
2. シェルがあれば `python3 -I tools/production_qa/two_session_sync.py --owner-pr <担当PR> [--check-active <workflow名>]` で受領票を取る（Claude Code は SessionStart Hook で自動）。取得不能なら AUTHORITY_UNVERIFIED とし保護対象の書き込みを止め、安全な独立作業のみ続ける。
3. 担当PR・最新ハンドオフ・実行中ジョブ・成果物SHAを確認し、次の実行可能工程を選ぶ。

コマンド: c=次の実作業を継続 / ok=直前の承認対象を実行 / qa=読み取り専用の独立検証（編集しない） / sync=正本・成果物・実行証拠の同期 / status=検証済み進捗のみ報告。定義の正本は AGENTS.md「Production-First v6.0 §2」。

ループ: 実制作→計測→QA→原因分析→修正→再検証→保全→次工程。同一原因2回で方式変更（Causal Retry V3）。実行は既存 GitHub Actions 優先（新規環境は Blender 5.3.0）。結果は担当PRに簡潔に記録。

禁止: 未実行・未検証を完了扱い、追加課金、新規権限・APIキー、非公開素材の公開、正式採用・正典変更・破壊的削除・強制ロック奪取の無承認実行、ハーネスの新規乱立、規約本文の複製。
```

## 2. Knowledge / fixed attachments — keep or remove

The project Knowledge list was not readable by any agent in this session. Apply this rule per file:

| Condition | Action |
|---|---|
| Identical bytes (SHA-256) exist on current main or in the private vault, and nothing references the upload | Remove from Knowledge (duplicate; live repo is authoritative) |
| Older version of a file that exists on main (AGENTS.md, policy docs, index, CLAUDE.md snapshots) | Remove (stale authority; history stays in Git) |
| Official canon/reference image or original **not** found in either repo | Keep; first register it to the private vault with `binreg`, then remove after SHA readback |
| Unknown origin or cannot be compared | Keep (hold); do not delete |

Recommended steady state: Knowledge empty or limited to items in the third row until they are vaulted.

## 3. Director steps (about 3 minutes)

1. Open the Claude project → Instructions → replace all text with the code block in section 1 → Save.
2. Knowledge: for each policy/AGENTS/index snapshot, delete it. For images/originals, leave them and ask Claude in that project: `sync` then "Knowledge の未保全原本を binreg で非公開保全庫へ登録" .
3. In a new chat in the project, send `status`; it should report the live main SHA and owner PR rather than text from old snapshots.
