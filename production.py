"""Owner setup, production checks and searchable, source-backed methods."""

from pathlib import Path
import json, sqlite3, tempfile, subprocess, sys, re
from contextlib import closing
import maintenance as m
from survey import safe, digest

QUESTIONS = [
    ("name", "What is the working title?"),
    ("experience", "What are you making and what should playing it feel like?"),
    ("goal", "What is the player trying to achieve?"),
    ("mode", "Story or session? [story/session]"),
    ("endpoint", "What happens at the ending or end of a session?"),
    (
        "conditions",
        "Work backward. What must players choose, learn or do just before that, then earlier? Separate steps with |",
    ),
    ("progression", "What changes or carries forward?"),
    ("platforms", "Which platforms? Separate with |"),
    ("engine", "Which engine? [web/unreal/loop/other/undecided]"),
    ("tools", "Which other tools have you chosen?"),
    ("boundary", "What defines the finished game?"),
    ("milestone", "What should the first scene prove?"),
    ("acceptance", "How will you check that? Separate checks with |"),
    ("open", "Which decisions remain open? Separate with |"),
]


def onboard(db, project, root):
    import play

    c = {"template": "blank"}
    for k, q in QUESTIONS:
        v = input(q + " ").strip() or "Undecided"
        if k == "mode":
            v = {
                "story": "narrative",
                "session": "session",
                "narrative": "narrative",
            }.get(v.lower())
            if not v:
                raise ValueError("Choose story or session")
        c[k] = (
            [s.strip() for s in v.split("|") if s.strip()]
            if k in ("conditions", "platforms", "acceptance", "open")
            else v
        )
    if c["engine"].lower() not in ("web", "loop", "unreal"):
        c["initializer"] = (
            input("Which editor, version and creation step are required? ").strip()
            or "Engine undecided. Choose an editor and confirm its project marker before import."
        )
    path = safe(root)
    with tempfile.TemporaryDirectory() as temp:
        f = Path(temp) / "answers.json"
        f.write_text(json.dumps(c))
        args = dict(root=str(path), config=str(f), intent=c["goal"])
        view = play.cli(db, "start-game", project, **args)
        print(json.dumps(dict(answers=c, layout=view), indent=2))
        if input("Type APPLY to create this layout: ") != "APPLY":
            return {"created": False}
        result = play.cli(db, "start-game", project, **args, apply=view["review"])
        checked = consult(db, project, "check-setup")
        if c["engine"].lower() == "web":
            # Exercise only our exact starter, isolated from future project scripts.
            import starter

            shadow = Path(temp) / "clean"
            for n, text in starter.layout(c)[1].items():
                p = shadow / n
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf8")
            (shadow / "Runtime").mkdir()
            (shadow / "Builds").mkdir()
            for target in ("Test", "Ship"):
                subprocess.run(
                    [sys.executable, "-I", "Tools/build.py", target],
                    cwd=shadow,
                    check=True,
                    capture_output=True,
                    timeout=20,
                )
                if target not in (shadow / "Builds" / target / "index.html").read_text(
                    encoding="utf8"
                ):
                    raise ValueError("Scene selection failed")
            checked["starter_smoke"] = (
                "Test and Ship commands passed on clean copies of generated inputs."
            )
        with closing(sqlite3.connect(db)) as conn, conn:
            checked["entry"] = m.append(
                conn,
                project,
                "evidence",
                dict(layout_review=view["review"], verification=checked),
            )
        return dict(setup=result, verification=checked)


EPIC = "https://dev.epicgames.com/documentation/en-us/unreal-engine/"
GEAR = [
    "outputs/Example - Compass Concept Sheet.png",
    "assets/Props/Gear_Compass/Gear_Compass_work.blend",
    "assets/Props/Gear_Compass/SK_Gear_Compass.fbx",
    "outputs/SampleLevel/Content/Props/Gear_Compass/SK_Gear_Compass.uasset",
    "assets/Alex/anim/Alex_GearDemo.blend",
    "outputs/SampleLevel/Source/SampleBlockout/Gameplay/ExampleCharacter.cpp",
    "outputs/SampleLevel/Source/SampleBlockout/Gameplay/ExampleHUD.cpp",
    "outputs/Example - Gear Waking Review.png",
]
RULE = "outputs/SampleLevel/Source/SampleBlockout/SampleBlockout.Build.cs"
WIN = [
    "src/rules.js",
    "src/bubbles.js",
    "src/blocks.js",
    "src/main.js",
    "tools/build.cjs",
    "loop.project.json",
]


def card(problem, scope, steps, example, sources, check, failure):
    return dict(
        problem=problem,
        applies=scope,
        steps=steps,
        example=example,
        sources=sources,
        verify=check,
        history=failure,
    )


BOOK = {
    "placement": card(
        "Where does this asset or level belong?",
        "Engine requirement for Unreal packages. Project practice for source art.",
        [
            "Locate the project manifest and selected map. Separate original, import and generated output.",
            "Prototype in a test map. Record the package and shipping map that consume the asset.",
            "For Unreal moves inspect Reference Viewer, move in Content Browser, fix redirectors and resave referencers.",
        ],
        "Sample Level uses assets/Props for the editable gear and Content/Props for the imported skeletal mesh.",
        [
            EPIC + "directory-structure-in-unreal-engine",
            EPIC + "asset-redirectors-in-unreal-engine",
            *GEAR[:4],
        ],
        "Reopen both maps, check soft paths and packaged references, exclude test maps.",
        "Moving package files in Explorer can strand references. A folder name alone cannot prove shipping status.",
    ),
    "mechanic": card(
        "What must be decided before implementing a mechanic?",
        "Observed in Puzzle Example. Proposed check for any reward or irreversible transition.",
        [
            "Name the irreversible player event, reward, persistence boundary and visible response.",
            "Agree on what survives a kill and whether replay is allowed.",
            "Trace all rule variants to a single commit point. Compare the last action, animation and save timestamps.",
        ],
        "A winning action resolves before finishLevel saves. Earlier Android level 11 interruption at 437 ms lost the win.",
        WIN
        + [
            "TRIAL.md (Workbench)",
            "https://developer.android.com/guide/components/activities/activity-lifecycle",
        ],
        "Kill before and after the animation using disposable state. Relaunch twice and compare level, clears and currency.",
        "Waiting for the win card missed the unsafe interval. No fix accepted.",
    ),
    "parallel": card(
        "How can visuals and gameplay progress together?",
        "Observed gear chain. Proposed iteration procedure.",
        [
            "Pin the gameplay event, camera distance and input window.",
            "Use the same attachment and event in a rough test while art iterates on the editable source.",
            "Trace the export, imported mesh, character binding, animation and HUD. Compare normal play and close views.",
        ],
        "Alex’s compass links concept, Blender original, skeletal import and waking presentation.",
        GEAR + ["tasks/todo.md"],
        "Check grip, clipping, readability during motion and all input exits. Keep owner approval separate.",
        "The close view exposed aim and journal alignment regressions. Earlier fixes do not prove packaged performance.",
    ),
    "reuse": card(
        "What does the engine already provide?",
        "Unreal staging requirement for these declared loose inputs.",
        [
            "Read module rules, config and runtime loaders before adding a copier.",
            "Inspect the manifest for each declared dependency and hash the staged and packaged copies.",
            "Search related work outside the playable campaign separately.",
        ],
        "Sample Level declares SampleWalk.csv and Sample_QA_Route.csv as NonUFS. ExampleTown is separate production work.",
        [
            RULE,
            "outputs/ExampleTown-Millrace/ExampleTown-Level-Notes.md",
            EPIC
            + "build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine",
        ],
        "Parse rows, compare staging and archive, then exercise route selection and a cold reload.",
        "A playable-root inventory missed settlement work. A matching package alone does not demonstrate runtime use.",
    ),
    "quality": card(
        "Does it play and perform to the intended visual standard?",
        "Proposed procedure with observed camera and sound failures.",
        [
            "Agree on hardware, resolution, target frame time, memory and a visible player outcome. Leave unspecified targets open.",
            "Measure a repeatable packaged route with a profiler. Compare frame-time spikes against matched captures.",
            "Run behind and side views, sound enabled and muted. Check mixer and camera logs. Ask a fresh player what changed before prompting.",
        ],
        "The wheel capture used one angle twice and benchmark disabled sound. Retest separated angles and checked the device.",
        ["work/WB03/Review/REVIEW.md", "tasks/todo.md"],
        "Attach build hash, route, frame, settings and profiler trace. Label headless work. Leave perception and unmeasured budgets open.",
        "Correct filenames did not guarantee different cameras. Audio initialization cannot establish audibility.",
    ),
}


def methods(d, query=""):
    words = set(re.findall("[a-z0-9]+", query.lower())) - set(
        "what does the and for should this where how with a to of in is".split()
    )

    def score(s):
        return sum(w in s.lower() for w in words)

    hints = {
        "mechanic": {"save", "win", "animation", "mechanic", "reward", "persistence"},
        "reuse": {"build", "route", "csv", "engine", "staging", "dependencies"},
        "placement": {"placement", "move", "asset", "level", "folder", "map"},
        "parallel": {"gear", "bracer", "presentation", "parallel", "gameplay", "art"},
        "quality": {"performance", "budget", "visual", "quality", "fps", "camera"},
    }
    order = sorted(
        BOOK,
        key=lambda k: (
            score(k + " " + str(BOOK[k]))
            + 10 * (k == query)
            + 4 * len(hints[k] & words)
        ),
        reverse=True,
    )
    ranked = sorted(
        ((score(n), i, n) for i, n, _ in d["files"] if words and score(n)), reverse=True
    )[:12]
    return dict(
        procedures={k: BOOK[k] for k in order[: 2 if words else 5]},
        related=[str(Path([d["root"], *d["extra"]][i]) / n) for _, i, n in ranked],
        findings=d["findings"][:6],
        history=d.get("recent", []),
    )


def verify(d):
    root = safe(d["root"])
    checks = {}
    traces = {}

    def test(label, condition):
        checks[label] = bool(condition)

    def exists(n):
        return safe(root / n).is_file()

    def read(n):
        return safe(root / n).read_text(encoding="utf-8-sig") if exists(n) else ""

    test("instructions", exists("AGENTS.md"))
    if d["adapter"] == "Unreal Sample Level":
        for n in GEAR:
            test(n, exists(n))
        test(
            "mesh binding",
            "/Game/Props/Gear_Compass/SK_Gear_Compass" in read(GEAR[5]),
        )
        test("HUD trace", "gear" in read(GEAR[6]).lower())
        prefix = "outputs/SampleLevel/"
        test(
            "module",
            any(
                x["Name"] == "SampleBlockout"
                for x in json.loads(read(prefix + "SampleBlockout.uproject"))[
                    "Modules"
                ]
            ),
        )
        hit = re.search(
            "^GameDefaultMap=/Game/([^\\r\\n.]+)",
            read(prefix + "Config/DefaultEngine.ini"),
            re.M,
        )
        test("default map", hit and exists(prefix + "Content/" + hit[1] + ".umap"))
        for n in ["SampleWalk.csv", "Sample_QA_Route.csv"]:
            rows = read(prefix + n).strip().splitlines()
            test(
                n,
                ("$(ProjectDir)/" + n + '", StagedFileType.NonUFS') in read(RULE)
                and rows
                and all(
                    len(r.split(",")) == 3
                    and all(__import__("math").isfinite(float(x)) for x in r.split(","))
                    for r in rows
                ),
            )
            traces[n] = len(rows)
        traces["settlement"] = d.get("settlement", [])
        test(
            "separate settlement",
            any(
                safe(Path(p) / "TownDemo.uproject").is_file()
                for p in traces["settlement"]
            ),
        )
    elif d["adapter"] == "Loop":
        test(
            "Loop manifest",
            json.loads(read("loop.project.json")).get("format") == "loop-project",
        )
        for n in WIN:
            test(n, exists(n))
        text = read("src/main.js")
        for marker in [
            "game.save('progress'",
            "function finishLevel()",
            "if (!busy() && !modal)",
            "finishLevel();",
        ]:
            traces[marker] = [
                i for i, s in enumerate(text.splitlines(), 1) if marker in s
            ]
            test(marker, traces[marker])
        test("module builder", "project.modules =" in read("tools/build.cjs"))
    elif d["adapter"] == "Unreal":
        for n in d["engine_inputs"]:
            test(n, exists(n))
        traces["module roots"] = d["engine_inputs"]
        for f in d["findings"]:
            if f["status"] in ("declared input", "unresolved input"):
                test(f["path"], exists(f["path"]))
    elif exists("game.json") and exists("PATHS.md"):
        import starter

        c = json.loads(read("game.json"))
        dirs, files, init = starter.layout(c)
        for n in dirs:
            test(n, safe(root / n).is_dir())
        for n in files:
            test(n, exists(n))
        if c["engine"].lower() == "web":
            test(
                "builder syntax",
                compile(read("Tools/build.py"), "Tools/build.py", "exec"),
            )
            for target in ["Test", "Ship"]:
                n = "Scenes/" + target + "/level.json"
                if exists(n):
                    test(n, isinstance(json.loads(read(n)), dict))
        else:
            traces["initializer"] = init
    else:
        traces["scope"] = (
            "Only instructions and known file paths checked. No verified engine adapter."
        )
    return dict(
        root=str(root),
        checks=checks,
        observations=traces,
        passed=all(checks.values()),
        limits="Static setup checks only. No editor launch, import, game run or creative judgment.",
    )


def lesson(db, project, procedure):
    required = {
        "problem",
        "applies",
        "steps",
        "example",
        "sources",
        "verify",
        "history",
        "status",
    }
    if (
        not isinstance(procedure, dict)
        or set(procedure) != required
        or procedure.get("status") not in ("proposed", "observed", "failed")
    ):
        raise ValueError(
            "Supply procedure fields and proposed, observed or failed status"
        )
    for k, v in procedure.items():
        if k in ("steps", "sources"):
            if (
                not isinstance(v, list)
                or not v
                or not all(isinstance(x, str) and x.strip() for x in v)
            ):
                raise ValueError("Expected a list for " + k)
        elif not isinstance(v, str) or not v.strip():
            raise ValueError("Supply " + k)
    with closing(sqlite3.connect(db)) as conn, conn:
        m.get(conn, project, "inventory")
        return dict(
            entry=m.append(
                conn,
                project,
                "evidence",
                dict(
                    procedure=procedure, authority="Builder report. No owner decision."
                ),
            )
        )


def lessons(conn, project, query):
    items = []
    for i, body in conn.execute(
        "SELECT id,body FROM entries WHERE project=? AND kind='evidence' AND body LIKE '%procedure%' ORDER BY id DESC",
        (project,),
    ):
        try:
            v = json.loads(body)
        except ValueError:
            continue
        if isinstance(v, dict) and isinstance(v.get("procedure"), dict):
            items.append(dict(id=i, procedure=v["procedure"]))
    words = set(query.lower().split())
    return sorted(
        items, key=lambda x: sum(w in str(x).lower() for w in words), reverse=True
    )[:8]


def consult(db, project, action, query=""):
    with closing(sqlite3.connect(db)) as conn:
        d = m.get(conn, project, "inventory")
        if action == "check-setup":
            return verify(d)
        result = methods(d, query)
        result["project_methods"] = lessons(conn, project, query)
        result["project_research"] = []
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='play_events'"
        ).fetchone():
            for i, b in conn.execute(
                "SELECT id,body FROM entries JOIN play_events ON entry=id WHERE project=? AND CASE WHEN json_valid(body) THEN json_extract(body,'$.event') END='research' ORDER BY id DESC LIMIT 10",
                (project,),
            ):
                result["project_research"].append(dict(id=i, **json.loads(b)))
        result["ledger"] = [
            dict(id=i, kind=k, excerpt=b[:360])
            for i, k, b in conn.execute(
                "SELECT id,kind,body FROM entries WHERE project=? AND (kind IN ('decision','handoff') OR instr(lower(body),lower(?))>0) ORDER BY id DESC LIMIT 6",
                (project, query),
            )
        ]
        result["local_sources"] = [
            n
            for n in GEAR + [RULE] + WIN
            if any(i == 0 and path == n for i, path, _ in d["files"])
        ]
        return result


def configure(commands):
    p = commands.add_parser(
        "onboard", help="Interview the owner, review paths and create a starter project"
    )
    p.add_argument("project")
    p.add_argument("root")
    p = commands.add_parser(
        "lesson", help="Append an observed, failed or proposed project procedure"
    )
    p.add_argument("project")
    p.add_argument("file")
    for name in ["playbook", "check-setup", "repair"]:
        p = commands.add_parser(
            name,
            help={
                "playbook": "Consult methods and project precedents",
                "check-setup": "Check production inputs without launching an editor",
                "repair": "Review directories, documentation and loose file moves together",
            }[name],
        )
        p.add_argument("project")
        if name == "playbook":
            p.add_argument("query", nargs="?", default="")
        if name == "repair":
            p.add_argument("file")
            p.add_argument("--apply")
            p.add_argument("--approval")


def tools():
    return [
        dict(
            name="record_procedure",
            description="Append project practice as evidence, preserving failures. Never grants approval.",
            inputSchema=dict(
                type="object",
                properties=dict(
                    project=dict(type="string"),
                    procedure=dict(
                        type="object",
                        properties={
                            k: (
                                {"type": "array", "items": {"type": "string"}}
                                if k in ("steps", "sources")
                                else {"type": "string"}
                            )
                            for k in [*BOOK["mechanic"], "status"]
                        },
                        required=[*BOOK["mechanic"], "status"],
                        additionalProperties=False,
                    ),
                ),
                required=["project", "procedure"],
                additionalProperties=False,
            ),
        ),
        dict(
            name="preview_repair",
            description="Review the exact directory, documentation, move and guide changes. Supply absolute JSON plan path. Application stays local.",
            inputSchema=dict(
                type="object",
                properties={"project": {"type": "string"}, "file": {"type": "string"}},
                required=["project", "file"],
                additionalProperties=False,
            ),
        ),
    ] + [
        dict(
            name=k,
            description=v,
            inputSchema=dict(
                type="object",
                properties=dict(
                    project=dict(type="string"),
                    **(
                        {"query": dict(type="string")} if k == "production_help" else {}
                    ),
                ),
                required=["project"],
                additionalProperties=False,
            ),
        )
        for k, v in [
            (
                "production_help",
                "Find sourced procedures, previous failures and matching project work before implementing.",
            ),
            ("check_setup", "Read-only project-specific setup checks."),
        ]
    ]
