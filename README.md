# Frontier Studio

A local game production workbench for Windows. Keep the project brief, proposed changes, owner decisions, test evidence and handoffs together across development sessions. Use the desktop interface, command line or a compatible MCP client.

## Linux packages

See the [Debian and Arch installation guide](packaging/linux/README.md) and [GitHub releases](https://github.com/RedWoodOG/Frontier-Studio/releases).

## Windows quick start

Use Python 3.13 in a writable checkout on Windows. From PowerShell in the repository root, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install Pillow
.\.venv\Scripts\python.exe start_studio.py
```

This initializes a local SQLite ledger and opens the desktop interface. Begin with an empty folder or a disposable copy of your game. Keep the ledger and project files private. Back them up separately from this code. Review any proposed file operation before approving it.

Run `python workbench.py --help` in the same environment for command-line options. The [workflow guide](WORKFLOWS.md) covers project setup and MCP. The optional Rust analyzer lives in [architecture-core](architecture-core).

## Scope

The main branch contains the Studio 21 baseline. [Automatic continuity](https://github.com/RedWoodOG/Frontier-Studio/tree/feature/automatic-continuity) is a separate engineering preview. It tests getting project context into supported AI sessions. Delivery and model use are not guaranteed.

This source snapshot excludes private game projects, local launchers, production records and AI account settings. Some screens and analysis rules assume example project layouts. Two tests require private installation fixtures and are skipped. Run tests in a separate clean checkout with `python start_studio.py --init-only` followed by `python -m unittest discover`. External engines and AI clients require separate installation and configuration.


## Set up your own game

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


