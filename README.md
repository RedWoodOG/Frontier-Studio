<p align="center"><img src="mark.svg" width="96" height="96" alt="Frontier Studio logo"></p>

# Frontier Studio

Frontier Studio is a local workbench for making and testing games with an AI assistant. It keeps your design decisions, project files, test results and next steps connected across sessions. You choose the game engine, the assistant and which changes to approve.

Suppose a player gets stuck at a gate after loading a save. Studio can identify the game folder and bring up earlier findings. An assistant with access to your game and its tools can run the route, record what happened and leave the exact steps for a retest. The next session can start from that evidence.

Studio stores its records in a local SQLite database. Your assistant may send project content to its provider. Connect only trusted clients and exclude private files. You can use the interface and command line without an AI subscription.

[Install Studio](#install-studio) Â· [Test an existing game](#test-an-existing-game) Â· [Copy the testing prompt](#copy-the-testing-prompt) Â· [Workflow guide](WORKFLOWS.md)

## Install Studio

### Windows

**[Download Frontier Studio 0.4.2 for Windows x64](https://github.com/RedWoodOG/Frontier-Studio/releases/download/v0.4.2/frontier-studio-0.4.2-windows-x64.zip)**

Extract the entire ZIP into a writable folder outside your game. Close any older Studio instance and double-click **Start Frontier Studio.cmd**. Keep its console open while working. Python, Pillow and the native analyzer are included. See [START-HERE.txt](packaging/windows/START-HERE.txt) for the bundled Python path, MCP setup and backup instructions. A fresh extraction starts with an empty ledger.

In the examples below, portable users should substitute `runtime` for `.venv\Scripts`. [Check the release notes and hashes](https://github.com/RedWoodOG/Frontier-Studio/releases/tag/v0.4.2).

#### Optional Windows setup from source

Download the [source ZIP](https://github.com/RedWoodOG/Frontier-Studio/archive/refs/heads/main.zip) and extract it to a writable folder outside your game. With Python 3.13 installed, open PowerShell in the folder containing `start_studio.py` and run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install Pillow
.\.venv\Scripts\python.exe start_studio.py
```

Leave Studio running and open a second PowerShell window in the same folder for the commands below. Back up `workbench.sqlite3` separately from your game.

### Linux

Download the matching package from the [Linux preview release](https://github.com/RedWoodOG/Frontier-Studio/releases/tag/v0.4.2). Run **one** installation command in the download folder.

```sh
# Debian 13, amd64
sudo apt install ./frontier-studio_0.4.2-1_amd64.deb
```

```sh
# Arch Linux, x86_64
sudo pacman -U ./frontier-studio-0.4.2-1-x86_64.pkg.tar.zst
```

Launch `frontier-studio` as your regular user. The ledger normally lives in `~/.local/share/frontier-studio`. See the [Linux guide](https://github.com/RedWoodOG/Frontier-Studio/blob/v0.4.2/packaging/linux/README.md) for checks, storage options and preview limitations.

## Test an existing game

### 1. Register a test copy

Make a disposable copy of your game. A copied game may still use your normal saves or sync them to the cloud. Use an isolated test profile and disable sync for that profile before launching. If you cannot isolate saves, limit testing to static checks.

Replace the sample folder below with the **absolute path to your test copy**. Use a unique project ID in place of `harbor-qa` and keep it consistent. These commands inventory the folder, save the results in Studio and print findings. They do not play the game.

**Windows PowerShell**

```powershell
$studio = ".\.venv\Scripts\python.exe"
& $studio workbench.py inspect-existing harbor-qa "C:\Games\Harbor QA"
& $studio workbench.py read harbor-qa findings
```

**Linux terminal**

```sh
frontier-studio --cli inspect-existing harbor-qa "$HOME/Games/Harbor QA"
frontier-studio --cli read harbor-qa findings
```

### 2. Connect one assistant

Use an assistant that supports local Model Context Protocol (MCP) tools. To run gameplay tests it also needs permission to launch the test build and use your engine's test runner or input controls. Studio provides project records and evidence tools. It cannot supply missing engine access or play every game automatically.

In your client's MCP settings, add a **stdio** server named `frontier-studio`. On Windows replace `C:/Tools/Frontier-Studio` everywhere with the folder you extracted. Enter each argument separately.

| Platform | Command | Arguments in order |
| --- | --- | --- |
| Windows | `C:/Tools/Frontier-Studio/.venv/Scripts/python.exe` | `-X` `utf8` `C:/Tools/Frontier-Studio/workbench.py` `--db` `C:/Tools/Frontier-Studio/workbench.sqlite3` `serve` |
| Linux | `/usr/bin/frontier-studio` | `--cli` `serve` |

Restart or reconnect the client. Ask it to call `project_read` with project `harbor-qa` and view `status`. Confirm the project before launching anything. If the tool is missing, check the server command. If the project is missing, check that Studio and the client use the same ledger and OS account.

### Find code, assets and checks

Ask your assistant to use these views of `project_read` after registration. The first request builds an index in the local ledger. Subsequent searches reuse it. **Repeat `inspect_existing` after changing files** to invalidate the snapshot. Keep the same project ID and boundaries. No files are moved.

| View | Example query | What to look for |
| --- | --- | --- |
| `map` | Leave blank | Project roots, engine markers, folder counts, gameplay systems and test leads |
| `assets` | `hero` | Art sources, imported content, scenes, animation, audio and other recognized files |
| `code` | `gate.png` or `MovePlayer` | Source files, likely declarations, quoted references and line numbers |
| `checks` | Leave blank first, then try `collision` | Possible missing inputs, case errors, unresolved includes and tests to try |

Each result's root number indexes the returned roots starting at zero. Search matches all supplied words as literal substrings (up to 12 terms). Use `next_offset` to fetch more rows, up to 100 per page. In checks, a query filters file rows and selects test suggestions separately.

```text
Use Frontier Studio to read the project map for harbor-qa. Find the
gate's art, scene and movement code. Show me the exact file locations.
Review checks first without a filter, then for collision. Separate test
fixtures, generated dependencies and real gameplay risks. Tell me how
you would test the gate from both sides before changing anything.
```

CLI examples after registration

```powershell
& $studio workbench.py read harbor-qa map
& $studio workbench.py read harbor-qa assets --query gate
& $studio workbench.py read harbor-qa code --query MovePlayer
& $studio workbench.py read harbor-qa checks --query collision
```

On Linux replace `& $studio workbench.py` with `frontier-studio --cli`. Reconnect existing MCP clients after upgrading. Assistants must actually call the tools to receive these results.

The index is a static aid. Vendor files are path-only. With a nested production candidate, top-level work and pipeline-test copies outside that candidate also stay path-only. Unreal engine and generated includes may require module search paths. See code rows for those leads. It stores paths, names and reference strings locally. Register trusted folders only and use `--exclude` for private subfolders. It skips large text files (over 2 MiB) and bounds text analysis to about 192 MiB and 250,000 facts. Check coverage before drawing conclusions. It cannot see inside binary asset packages or reliably resolve dynamic loads. Confirm with the engine and a playable build. Missing name matches are questions for review, never proof of missing features.

### Copy the testing prompt

Paste this into your connected assistant. Replace the project ID, test folder and player goal. For a first pass, choose one short route with an observable result.

```text
Use Frontier Studio to test my game. This is a test-only session.

Project ID: harbor-qa
Test folder: C:/Games/Harbor QA
Player goal: Restore power, pass through the gate, save, quit, reload
and confirm the gate stays open and the player can still get through.

1. Read the Studio project status, findings and prior evidence with
   project_read. Confirm the project root matches my test folder.
   Read the game's instructions. Stop if the project or folder is wrong.
   Read map and checks. Use assets and code to trace the player goal.
2. Identify the build, launch command, test runner and save location.
   Use only the disposable copy and an isolated, unsynced test profile.
   If isolation is uncertain, do static checks only and explain why.
   Do not edit source or assets, install tools, publish anything, change
   my real saves or approve changes. You may write test output, disposable
   saves and Studio evidence and handoff records.
3. Run relevant existing tests. Then launch the game if possible.
   Attempt the goal with normal player controls. Check what happens
   before power is restored, after it is restored and after a full restart.
   Try approaching the gate from both sides. Repeat any failure from
   a known starting state. Do not use teleportation to prove movement.
4. Separate static checks, automated tests and observed gameplay.
   If you cannot control or see the game, say exactly what is untested.
   A successful build or a screenshot alone cannot prove the route works.
5. Keep logs or captures in a dedicated test output folder. Use
   record_evidence for real artifacts with the build, scene, mode and
   what to inspect. If a relevant Studio finding exists, use its ID and
   the returned evidence ID in session_handoff with the next retest step.
   Otherwise put the next step in your report. Never invent IDs.
6. Report each check as passed, failed, blocked or not run. For each
   failure give severity, steps to reproduce, expected and actual behavior,
   frequency and evidence path. End with the highest-priority next action.
   Wait for my approval before fixing anything.
```

For another game, change the goal and the checks in step 3 together. For example, test whether a player can finish the tutorial using only a controller, then reconnect it midway and verify that the same player regains control.

To review saved evidence, run `.\.venv\Scripts\python.exe workbench.py read harbor-qa evidence` on Windows or `frontier-studio --cli read harbor-qa evidence` on Linux. Keep the original captures with your test records.

## Scope

The main branch contains the Studio 21 baseline. [Automatic continuity](https://github.com/RedWoodOG/Frontier-Studio/tree/feature/automatic-continuity) is a separate engineering preview. It tests getting project context into supported AI sessions. Delivery and model use are not guaranteed.

This source snapshot excludes private game projects, local launchers, production records and AI account settings. Some screens and analysis rules assume example project layouts. Two tests require private installation fixtures and are skipped. Run tests in a separate clean checkout with `python start_studio.py --init-only` followed by `python -m unittest discover`. External engines and AI clients require separate installation and configuration.


## Set up a new game on Windows

    python workbench.py onboard my-game C:/Games/MyGame

Choose an unused project ID. Use a new or empty folder under an existing parent. Answer the questions in plain language. For a story, start with the ending and work backward through the decisions and discoveries that make it possible. Use | to separate successive steps or checks. Keep unknowns open. Review the layout, type APPLY only to create the setup, then read PRODUCTION.md, PATHS.md and AGENTS.md.

The web target starts blank. Try python Tools/build.py Test from the project root and open Builds/Test/index.html. Use Ship to package the main scene. The wizard smoke-tests both commands in an isolated copy. Unreal needs the installed Project Browser and a C++ toolchain. Loop needs its editor and a generated loop.project.json. Follow PATHS.md before importing into either. These layouts leave engine initialization pending. An unknown engine gets a provisional map with the dependency you specify. MCP start_game supports reviewed JSON intake as described in [the gameplay workflow](WORKFLOWS.md).

## Organize an existing project

    python workbench.py inspect-existing my-game C:/Games/MyGame
    python workbench.py read my-game findings
    python workbench.py read my-game inventory --query level
    python workbench.py guide my-game
    python workbench.py check-setup my-game

Pass --extra for a separate production tree and --exclude for a boundary. An omitted option reuses the previous survey setting. Inventory categories are inferred. Check manifest evidence, module inputs, scoped instructions and history before adopting them. Generic projects may need a project-specific adapter. check-setup reports its scope. Run the relevant actual entry point on a protected copy.

## Reconcile a ledger proposal before moving files

Start with a proposal recorded through record or MCP record_entry. For new work use a JSON body with an operations array. Stable IDs are local to a proposal. The planner assigns missing IDs by entry and ordinal. For example, a move can depend on a directory while an unrelated item stays deferred.

```json
{"operations":[
  {"id":"folder","kind":"mkdir","path":"History"},
  {"id":"note","kind":"move","from":"old.md","to":"History/old.md","requires":["folder"],"finding":"ownership","why":"Separate older notes","checks":["Read the relocated note"]},
  {"id":"later","kind":"review","description":"Inspect older links"}
]}
```

Use a finding from the actual project's inspection. Use group for an indivisible set, requires for prerequisite IDs and parent for a pilot covered by a directory move. Keep moves in dependency order. Unsupported or engine-managed changes must be held for manual work.

    python workbench.py proposal-ops my-game ENTRY
    python workbench.py proposal-ops my-game ENTRY --confirm EXTRACTION_HASH
    python workbench.py plan my-game selection.json
    python workbench.py dry-run my-game PLAN_HASH
    python workbench.py apply-plan my-game PLAN_HASH
    python workbench.py rollback my-game CHANGE_ID

Review the original text, every extracted operation and the context before confirmation. Confirmation freezes the inventory and does not authorize a move. Use the returned selection object as selection.json, replacing the placeholder decisions. For example

```json
{"catalog":"EXTRACTION_HASH","decisions":[
  {"id":"folder","status":"included"},
  {"id":"note","status":"included"},
  {"id":"later","status":"deferred","reason":"Independent review scheduled separately"}
]}
```

Every ID must appear exactly once. All statuses except included require a reason. Alternatives are deferred, manual, blocked, rejected and covered. For covered specify covered_by with the parent ID. Only included safe loose-document moves and directory creations can execute through apply-plan. An accounted-for plan can be complete with nothing executable. Apply only with actual authorization. Review the plan again if files, references or blockers change. Old unlinked move lists and saved plans are readable, but cannot be applied without reconciliation.

For prose, the first preview preserves each nonblank line and flags possible arrow pairs. Unknowns stay visible and cannot execute. For an exact transcription use --mapping FILE on both proposal-ops commands. Supply the returned source sha256, operations with line numbers, and a context object keyed by all remaining nonblank line numbers with reasons. Review multiple operations within one line manually. The two historical transcriptions in proposal_maps/ are bound to exact source hashes. Their rows include associated inspection findings and label the later archive pilot. They do not authorize implementation.

MCP proposal_operations takes project and entry. plan_operations accepts project and selection. dry_run_plan accepts project and review. preview_repair accepts the same selection as an absolute JSON file. Confirmation, apply and rollback stay local. For a standalone repair the complete specification itself is the reviewed scope. Do not copy a partial ledger proposal into a standalone repair. Keep changes/ alongside the database for recorded inverses and file backups.



## Correct a layout

Create a small JSON specification. A guide-only repair needs just the reason. Directory creation, moves, exact documentation patches and location labels are optional. Use a finding ID from this project's inventory. See [the exercised example](repair-example.json).

    python workbench.py repair my-game changes.json
    python workbench.py repair my-game changes.json --apply REVIEW_HASH --approval "Source and scope of actual authorization"
    python workbench.py guide my-game
    python workbench.py rollback my-game CHANGE_ID

Study the diff, missing parents, consumers and checks before applying. Application requires a matching review and the source of authorization. The terminal is trusted. A hash detects changes and cannot authenticate an owner. MCP preview_repair accepts project and the absolute file path. It only previews. repair refreshes the managed AGENTS.md section, inventory and recorded locations in the same batch. It verifies paths and setup, then returns an evidence ID and backup directory. A failed check reverses the batch. Rollback refuses later file drift or unrelated directory contents. Back up changes/ with the database.

Only loose .txt and .md files can move automatically. Use unique, exact old/new text for documentation edits. The literal name scan cannot prove there are no dynamic, binary, external or large-file references. For Unreal packages follow the returned Content Browser and redirector steps and verify maps in an isolated project. Source refactors and engine operations remain manual. Reinspect after external changes. The 0.3 plan/dry-run commands still support single-purpose inspections.

## Ask before building

    python workbench.py playbook my-game "where should this asset go"
    python workbench.py playbook my-game "what could go wrong with a save during animation"
    python workbench.py lesson my-game procedure.json

Without a query all five procedures appear. Use placement, mechanic, parallel, reuse or quality to focus a search. Consult production_help and play_context through MCP. Read check_setup and project_read for current evidence. Add local lessons with record_procedure or lesson. Supply problem, applies, steps (list), example, sources (list), verify, history and status (proposed, observed or failed). Each addition is a builder record. Use record_evidence and session_handoff for the actual artifact, finding and next action. Creative acceptance stays with the owner.

## Protect the work

    python workbench.py processes
    python verify.py new-backup-name
    python snapshot.py files.json C:/Backups/Selected
    python snapshot.py C:/Backups/Selected C:/Backups/Recovered --restore

Use a new name for each database check. For a different ledger use python restore_check.py ABSOLUTE_DB NEW_NAME. Verification compares the source, backup and separate restore, then reads through fresh MCP processes. For external files supply an explicit JSON mapping such as {"Art/tree.blend":"F:/Game/Art/tree.blend"}. snapshot checks each copy by SHA-256. Restore into a new directory and inspect before replacing anything. Keep a second copy off the workstation. The ledger alone cannot restore media or project files.

Use heavy-run with the installation's heavy.lock for participating foreground jobs. Existing sessions, external races and detached child processes are outside the shared guard. See [workflow details](WORKFLOWS.md) for client configuration, review and game passes. Run python smoke.py and python -m unittest test_production test_release test_play test_planning for local checks.


