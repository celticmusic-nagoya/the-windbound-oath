# TWO — Gemini reference import only (never merge)

Source main at packaging: 39001278fcd5803fbc0aa78c023a3360740cc3f1
Decision at packaging: TWO-CHARACTER-HYBRID-20261201

このブランチは静的な受渡し専用。mainへマージしない。ここにある規約は上記コミットの写しであり、将来も最新であることを保証しない。毎回の c/ok/新規作業の前に `python tools/production_qa/character_policy_preflight.py --export-dir TWO_MORWEN/00_CURRENT_AUTHORITY` を実行し、成功時のみ最新SHAのディレクトリ内の規約を読む。失敗時は LIVE_SYNC_BLOCKED として保護対象の書込みを行わず、安全な独立候補制作を継続する。前回のキャッシュや古いチャットに戻らない。

Geminiは独立候補・美術技術支援のみ。VRoid主軸、Blender補完、生成AI・画像→3Dは研究候補。モルウェン全身完成優先、6.25頭身。TripoSR V3/V4は比較履歴。原本・リース・正式採用を変更しない。詳細は docs/production/GEMINI_CURRENT_AUTHORITY_HANDOFF.md。SESSION_STATE.md に現行規約の取得手順と検証結果を保存し、旧規約の指示部分は履歴扱いとする。外部AIの実行権限や同期成功をこのブランチだけで主張しない。

All policy and design JSON blobs are exact public-main references; no protected originals, workflows, tokens, or native assets. Snapshot provenance: SNAPSHOT_SOURCE.json. Preserve the previous snapshot in Git history.
