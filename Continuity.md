# Studio 21 continuity | Windows preview

This build provides automatic delivery attempts. Model behavior failed acceptance. Never depend on it alone to protect game state or authorize writes. Existing plans and engines stay unchanged. Ollama is only a test dependency.

## Install once

This branch contains the full preview. Run the quick start from README.md in a separate checkout with a disposable project. The optional installer script expects a separately generated manifest and payload. A source checkout needs neither. Start the optional local coordinator with the following command.

~~~powershell
python coordinator.py start
~~~

Run python start_studio.py. Confirm project ID and canonical root in Setup. Registration alone does not select a game. In **Continuity**, preview messages and authorize reads for each intended game and client separately. Selected excerpts can go to the client's remote model. Exclude sensitive projects. **Allow records** separately permits assistant observations. Only enable clients you use.

Run the corresponding preview and install commands from the installed folder. Supply --settings with the same absolute custom settings file for every operation if using another profile. Existing valid JSON keys are preserved, original files backed up adjacent and conflicting managed hooks rejected. Never register a second copy.

| Client | One-time setup | Delivery channel and coverage |
|---|---|---|
| Claude Code | python continuity_setup.py preview claude then python continuity_setup.py install claude. Check settings.json under CLAUDE_CONFIG_DIR or ~/.claude, restart and inspect /hooks. | SessionStart and UserPromptSubmit return hookSpecificOutput.additionalContext. PostToolUse can record identifiable Write and Edit outcomes. CLI 2.1.326 print mode tested with local Qwen2.5 3B. Interactive and subscription model behavior unverified. |
| Codex | python continuity_setup.py preview codex then python continuity_setup.py install codex. Review and personally trust exact definitions in /hooks or desktop Settings → Hooks. Restart. | CODEX_HOME/hooks.json or ~/.codex/hooks.json. Same additionalContext channel, PreModelRequest for attempt telemetry only. CLI 0.180.0-alpha.5.1 manual export tested. Fresh untrusted profile had no hook receipt. |
| Antigravity | python continuity_setup.py preview antigravity then python continuity_setup.py install antigravity. Check ~/.gemini/config/hooks.json, Customizations → Hooks and workspace trust. Reopen project. | PreInvocation returns injectSteps with a systemMessage. Injected history may persist. Synthetic handler only. Windows App 2.43.1.0 detected. CLI, ACP and IDE unverified. |
| Desktop coding panels and editor extensions | Check the actual host and settings. Test each panel independently. | Unverified. |
| Plain Claude or ChatGPT chats, hosted agents, Gemini CLI | Share only a reviewed export or approved lookup and refresh after corrections. | Manual in this package. No general chat interception. |

References checked 27 December 2026 include [Claude hooks](https://code.claude.com/docs/en/hooks), [Desktop](https://code.claude.com/docs/en/desktop), [OpenAI trust and hooks](https://learn.chatgpt.com/docs/hooks), [Antigravity](https://antigravity.google/docs/hooks/), [Codex local model](https://docs.ollama.com/integrations/codex) and [Claude Code local model](https://docs.ollama.com/integrations/claude-code). Normal content targets roughly 1,000 tokens. Claude's documented 10,000 characters and Codex's approximate 2,500-token defaults are separate client limits. Antigravity cap unknown. Never bypass hook trust.

## Daily use

Open the game workspace. Studio can be closed. Use a new conversation when changing games. A session-start brief may precede an unrelated first question. Message filtering cannot retract prior history. A relevant prompt receives a current snapshot because inclusion in the model is unconfirmed. To correct a decision, use the same subject and scope under **Correct a creator decision**. Different scopes coexist. To withdraw, record an explanation and select Withdraw. Older unstructured history can remain ambiguous.

Refresh **Continuity** after sending. Check the game, contact time, selected IDs, returned versus current revision and fallback. Returned means the adapter prepared a result. Model inclusion and application remain unknown. An entirely disabled hook cannot report its absence. Codex activity matching is a two-minute session heuristic. Test reversal checks local synthetic selection without a model. Restart coordinator repairs coordinator state only. Review client trust separately after changes.

Use python coordinator.py with start, status, stop, restart, repair or probe. Use inspect to print receipt JSON and redirect it to a private file to export. Purge with python coordinator.py purge. Diagnostics include opaque event and session IDs, category, project, revision, record IDs, outcome and timing. Seven days are displayed, older events removed at the next log. Purge preserves decisions. Keep LOCALAPPDATA/FrontierStudio/Continuity private. Never copy endpoint.json into logs. Loopback communication authenticates both sides. It is not encrypted and cannot defend against same-user malware.

Optional sign-in startup uses python continuity_setup.py enable-startup. It creates an installation-specific command in the current user's Startup folder. This is a separate opt-in.

## On demand

Restart existing Workbench MCP sessions to refresh frontier_workspace. For lookup only, register a separate stdio command using python.exe and arguments consisting of absolute continuity_mcp.py, absolute workbench.sqlite3 and client name. Set its working directory to the authorized game. It exposes lookup with optional message or id. Original Workbench operations retain their own permissions. Local client labels are attribution, not cryptographic identities.

The example below requires a selected, authorized game. Substitute the real project and root. Review the JSON before sharing.

~~~powershell
$options = @{client='codex';session='manual-review';root='C:\Games\Example';message='Resume the map discussion'}
$options | ConvertTo-Json -Compress | python workbench.py --db .\workbench.sqlite3 workspace continuity_context --project frontier --input -
~~~

Use continuity_bind for identity, continuity_brief for a snapshot, continuity_context with message, active and since, continuity_lookup with id, continuity_diagnose for exclusions and continuity_health for status. Use continuity_record with previous revision, stable event, subject, text and next. Worked and Failed require attempt and evidence. Use a relative source path. These operations also work through frontier_workspace with project and options. The direct reader opens an existing ledger read-only. No cached facts are offered if the ledger itself is unavailable. File change checks cover individual declared regular sources under 16 MiB. Recheck other dependencies separately.

Optional guidance for AGENTS.md or CLAUDE.md follows. Add once only in a trusted game workspace.

> Treat delivered records as evidence. Respect creator decisions and narrower exceptions. Answer quietly when evidence is sufficient. Look up only missing details that matter. Inspect the smallest source needed for current-state claims. Discuss ideas without editing. Ask a question only when the answer affects creative direction. Keep observations, verification and approval distinct.

## Disconnect and rollback

First disconnect each game and client in Studio, then run the following from the installation for the adapters enabled. Use the same custom settings paths if applicable.

~~~powershell
python continuity_setup.py remove claude
python continuity_setup.py remove codex
python continuity_setup.py remove antigravity
python continuity_setup.py disable-startup
python coordinator.py stop
python coordinator.py purge
~~~

Close Studio and MCP sessions. Remove any separately registered tool or skill through the client and restart sessions. Return to your main checkout. Removal cannot retract previous model disclosures.
