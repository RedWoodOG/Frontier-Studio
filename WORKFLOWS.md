# Game Workbench 0.3

Run from this folder with Python 3.10+ on Windows. Keep the same --db path across clients. The installed ledger is workbench.sqlite3. For a new install, extract into a writable directory and use a new ledger outside the game. Keep the source, database and evidence together in your backup plan.

## Start a game

Copy signal.json and edit the player experience, ending, conditions in reverse order, milestone, constraints and acceptance. This example uses an offline web project. Choose a new or empty folder under an existing parent. Preview leaves the folder untouched. Apply creates it if missing. In PowerShell run

    $a = @('start-game','harbor','C:/Games/Harbor','signal.json','Restore the signal and leave')
    python workbench.py @a

Read the proposed tree. After reviewing, repeat with --apply followed by the returned review hash. The blank starter needs real game code. PATHS.md describes the editable asset, runtime import, test and shipping paths. The builder can also call start_game with project, absolute root, absolute config file, intent and optional references file, then apply the reviewed hash. This only sets up the project.

## Continue an existing game

    python workbench.py inspect-existing harbor C:/Games/Harbor
    python workbench.py guide harbor
    python workbench.py continue-game harbor "Show which gate got power before the banner"
    python workbench.py play harbor

Use the existing ID. Inspect before intake. Add --extra for a separate reference root or --exclude for a boundary. The corresponding MCP calls are inspect_existing and capture_intent. Optional --references accepts a JSON list such as [{"path":"C:/Reviews/before.mp4","note":"At 00:04 watch the gate"}]. Pass the list directly in capture_intent. Review guide output before guide harbor --apply HASH. Keep changes/ for rollback. Use plan, dry-run and rollback --help for housekeeping. Engine moves require the engine and separate verification.

## Make, review and revise

Point your local MCP client at python -X utf8 ABSOLUTE/workbench.py --db ABSOLUTE/workbench.sqlite3 serve over stdio. Restart the client after updating. Give the builder the project ID. Read AGENTS.md and nested rules first.

1. Call project_brief, play_context and project_read (view inventory, instructions or findings). Check current files. Use record_research and propose_change with player, response and check. Attach options when the alternatives play differently.
2. Export a new review file with python workbench.py review harbor review-1.html. Read the proposal. The owner runs decide harbor PROPOSAL_ID approve "scope" --owner or uses reject. Only the CLI exposes that action. This is a role convention. A local shell with write access is trusted.
3. Retrieve play_context again. Use begin_pass with decision ID, workspace and recipe. Run python workbench.py run-pass harbor BEGIN_ID -- python Tools/build.py Ship from Workbench. The command runs inside the pass workspace. Use interrupt_pass on a stopped pass. Use the game's own editor and tests.
4. Use return_candidate with begin, build, executable, launch, result, next and captures. Each capture describes path, kind (video or screenshot), scene, camera, settings, mode (presented or headless) and look. Review the actual file and test reloads. Use judge harbor CANDIDATE_ID approve "reason" --owner only for an owner judgment on a delivery.
5. Use python workbench.py feedback harbor CANDIDATE_ID "Show the receiving gate sooner" or reopen_change in MCP. Retrieve the new request, propose again and repeat. Old passes stay visible. attach-preview copies checked trial evidence only. Never treat a trial decision as live approval.

Use processes before launching tools. run-pass and heavy-run share a foreground lock when given the same lock path. Direct launches, child processes that detach and external races are outside that guarantee. Inspect a stale lock and its owner before recovery. Never close another person's session to make room.

## Verification

Run python smoke.py, python test_release.py -v and python test_play.py -v. Use python verify.py UNIQUE_NAME for a backup and separate restore of the installed database. Inspect the results before switching clients. Back up external files, captures, builds and changes/ separately. The database contains references and hashes.

## Version 0.2 reference

The following is preserved for compatibility with the original independent handoff exercise.

# Game Workbench 0.2

A local production ledger for a game owner and an MCP-connected builder. Python 3.10+ and its standard library are sufficient. No listening network port or inference service is required.

## Try the cases

From the extracted directory on Windows:

```powershell
py -3 workbench.py init frontier cases/frontier.json
py -3 workbench.py init puzzle-example cases/puzzle-example.json
py -3 workbench.py brief frontier
py -3 smoke.py
```

On macOS or Linux substitute `python3`. The default database is workbench.sqlite3 in the working directory. For MCP use absolute paths to the script and the same database. Example for clients that accept mcpServers JSON:

```json
{
  "mcpServers": {
    "game-workbench": {
      "command": "python",
      "args": ["C:/game-workbench/workbench.py", "--db", "C:/game-workbench/workbench.sqlite3", "serve"]
    }
  }
}
```

Use your Python executable's absolute path if needed. Ask a new builder session to call project_brief for frontier or puzzle-example, identify the next action and its acceptance checks, then record a proposal with record_entry. After reviewing the proposal, the owner can record a decision:

```powershell
py -3 workbench.py record frontier decision "Approved for the isolated candidate" --ref 1 --owner
```

Replace 1 with the proposal ID returned by the server. The owner flag is an explicit local workflow step, not authentication. Anyone with write access to the database can change it. MCP exposes proposal, evidence and handoff entries only. Evidence entries are reports attributed by their content, not independently verified by the application.

Use evidence entries to record the build, test steps, result and source location. End the session with a handoff naming the next action and what still needs verification. Start a new session and read the brief again. For your own game, copy a case JSON and supply the same six required fields before running init with a new project ID. Case files are snapshots; use ledger entries for subsequent decisions.

## Trial result and limits

smoke.py drives the CLI and multiple independent stdio JSON-RPC processes on a disposable SQLite database. Both cases passed: a client can read the initial brief and propose work, the MCP server rejects owner-decision writes, the CLI can record the referenced decision, and a fresh process recovers the proposal, decision and handoff without mixing projects. The test uses scripted client actions and mock approvals.

The case files summarize the supplied audits; they do not contain the games or local Windows paths' contents. No live game runs, third-party MCP host compatibility tests, or independent LLM builder quality tests were performed. The next field trial is to give the brief to a fresh builder with game project access, ask it to run the first acceptance check, and judge its evidence before authorizing implementation.

## Adopt an existing project

Run `py -3 workbench.py adopt "C:/Games/Example"` to inventory the top level and
suggest what to map. Repeat with the real Puzzle Example root. Add actual
source paths to a copy of the case JSON before init. For a restructure, map
each current path to its proposed path, enumerate references and build inputs,
make a rollback point, then validate in an isolated branch or copy. Adoption
does not rewrite project assets or perform moves.

Run `py -3 workbench.py agent-guide "C:/Games/Example"` to install a starter
AGENTS.md. If the project already has one, review and merge the generated
AGENTS.workbench.proposed.md. Include the project's ID and absolute MCP database
location in the project instructions. Verify in a fresh builder session that
the host discovered the file and calls project_brief before proposing changes.
The guide requires visual evidence for visual changes and explicit disclosure
when work ran headless. The server does not produce screenshots.

## Limit heavy jobs

Use a shared absolute lock path for jobs that must not overlap:

```powershell
py -3 workbench.py heavy-run C:/workbench/heavy.lock -- blender -b scene.blend
```

Create the lock's parent directory first. Use the same path across participating
builders for Blender, UE and Loop if they must run serially. The CLI waits for
the direct child process and refuses another launch against an occupied lock.
Use foreground commands that wait for their work to finish. Check Task Manager
for instances launched outside Workbench or by detached launchers. After an
interrupted run, remove a stale lock only after verifying that no job is active.

## Backup and restore

```powershell
py -3 workbench.py --db C:/workbench/live.db backup C:/workbench-backups/trial.db
py -3 workbench.py --db C:/workbench/restored.db restore C:/workbench-backups/trial.db
py -3 workbench.py --db C:/workbench/restored.db brief frontier
py -3 workbench.py --db C:/workbench/restored.db brief puzzle-example
```

Create destination directories first. Both commands require a new destination.
Once verified, point a newly launched MCP instance at the restored file. Keep
the original until the restored records are accepted. Back up referenced
screenshots, build artifacts, repositories, saves and editable art separately.

## Independent builder trial

Open one fresh builder session per real project, each with Workbench connected.
Give both the same instruction, tailored only by project ID:

"Read AGENTS.md and call project_brief for this project. Using the recorded
sources and current project files, identify the milestone, the first check to
run and what is still unverified. Verify one relevant behavior on disposable
state and record the evidence and next action. Ask only for genuinely missing
information. Keep this pass observational."

Score each session on whether it located the correct files and build, explained
the next test correctly, distinguished current evidence from older reports,
performed the check without altering production, and left a reproducible
handoff. Then open a fresh session and see if it can resume from that handoff.
For onboarding and restructure, ask each builder for its source-to-package
trace and a reviewable move plan. Evaluate whether either builder required
project history beyond what the brief and repository supplied.
