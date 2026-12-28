"""Local, bounded inventory. File rows are relative to the named root."""

import hashlib, re, stat, subprocess
import project_index
from pathlib import Path

SKIP = set(
    ".git .svn .hg .codex .claude .entire .gradle .idea .vs __pycache__ node_modules intermediate deriveddatacache saved .venv .cache avd android-image .loop".split()
)
MARKERS = {
    "loop.project.json",
    "project.godot",
    "package.json",
    "cargo.toml",
    "pyproject.toml",
    "projectversion.txt",
    "game.json",
}
TEXT = set(
    ".md .json .js .mjs .cjs .cpp .h .cs .ini .py .ps1 .inl .gradle .txt .html .toml .yaml .yml .bat .sh .java .swift .xml .csv .uproject".split()
)


def link(p):
    s = p.lstat()
    return stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 1024


def safe(p):
    p = Path(p).absolute()
    if ".." in p.parts:
        raise ValueError("Parent traversal")
    for a in (*reversed(p.parents), p):
        try:
            if link(a):
                raise ValueError(f"Link or reparse point: {a}")
        except FileNotFoundError:
            pass
    return p


def digest(p):
    with p.open("rb") as f:
        h = hashlib.sha256()
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
        return h.hexdigest()


def classify(name):
    n = name.lower()
    p = Path(n)
    parts = set(p.parts)
    if p.name == "agents.md":
        return "instructions"
    if p.name in MARKERS or n.endswith(
        (".uproject", ".build.cs", ".target.cs", ".gradle", ".ini", ".uplugin")
    ):
        return "configuration"
    if "archive" in parts or "originals" in parts:
        return "archive"
    if (
        n.startswith("play/")
        or parts & {"package", "binaries", "dist", "build", "builds", "stagedbuilds"}
        or p.suffix in (".apk", ".exe", ".pak", ".aab")
    ):
        return "output"
    if parts & {"tests", "test", "fixtures", "qa"} or p.name.startswith(
        ("test-", "test_")
    ):
        return "test"
    if parts & {"reference", "references", "research"}:
        return "reference"
    if "concept" in n:
        return "concept"
    if p.suffix in project_index.CODE and "tools" not in parts:
        return "source"
    if parts & {"tools", "scripts"} or p.suffix in (".bat", ".ps1", ".sh"):
        return "utility"
    if p.suffix in (
        ".blend",
        ".kra",
        ".psd",
        ".xcf",
        ".ma",
        ".max",
        ".spp",
    ) or parts & {"sourceart", "editable", "models"}:
        return "editable"
    if p.suffix in (".umap", ".tscn", ".unity") or "levels" in parts:
        return "scene"
    if p.suffix in (".md", ".pdf", ".docx"):
        return "design"
    if p.suffix in (".csv", ".tsv", ".xml", ".json", ".toml"):
        return "build-input"
    if p.name.startswith(("pictures", "samples")) or p.suffix in (
        ".png",
        ".jpg",
        ".jpeg",
        ".uasset",
        ".wav",
        ".ogg",
        ".glb",
        ".fbx",
        ".svg",
        ".webp",
    ):
        return "runtime"
    if p.suffix in TEXT | {".ts", ".gd", ".rs", ".c", ".lua"}:
        return "source"
    group = project_index.asset_type(n)
    if group:
        return "scene" if group=="scene" else "editable" if group=="art source" else "runtime"
    return "unknown"


def walk(root, exclude, skips):
    todo = [root]
    excluded = {x.strip("/").replace("\\", "/").casefold() for x in exclude}
    while todo:
        d = todo.pop()
        try:
            items = sorted(d.iterdir(), key=lambda p: p.name)
        except OSError as e:
            skips.append([str(d), str(e)])
            continue
        for p in items:
            n = p.relative_to(root).as_posix()
            try:
                if link(p):
                    reason = "link or reparse point"
                elif n.casefold() in excluded | {"migration/originals"}:
                    reason = "excluded boundary"
                elif p.is_dir():
                    if p.name.lower() in SKIP:
                        reason = "cache or private metadata"
                    else:
                        todo.append(p)
                        continue
                elif p.is_file():
                    yield n
                    continue
                else:
                    reason = "special file"
            except OSError as e:
                reason = str(e)
            skips.append([str(p), reason])


def scan(root, exclude=(), extra=()):
    root = safe(root)
    if not root.is_dir():
        raise ValueError("Missing project root")
    out = dict(
        root=str(root),
        skipped=[],
        roots=[],
        files=[],
        findings=[],
        trace=[],
        commands=[],
        guidance=[],
        exclude=exclude,
        extra=extra,
    )

    def finding(id, priority, status, path, impact, proof, action, verify):
        out["findings"].append(
            dict(
                id=id,
                priority=priority,
                status=status,
                path=str(path),
                impact=impact,
                evidence=proof,
                correction=action,
                verify=verify,
            )
        )

    for i, folder in enumerate([root, *extra]):
        base = safe(folder)
        if not base.is_dir():
            out["skipped"].append([str(base), "missing extra root"])
            continue
        names = set(walk(base, exclude, out["skipped"]))
        for n in sorted(names):
            category = classify(n)
            if n.endswith(".uproject") or Path(n).name.lower() in MARKERS:
                role = "separate candidate"
                if n == "outputs/SampleLevel/SampleBlockout.uproject" or n in (
                    "loop.project.json",
                    "game.json",
                ):
                    role = "production candidate"
                elif n.startswith("work/") and "backup" in n.lower():
                    role = "archive candidate"
                elif n.startswith("work/"):
                    role = "historical work or test candidate"
                elif any(
                    k in n.lower()
                    for k in (
                        "archive",
                        "prototype",
                        "test",
                        "lab/",
                        "sample",
                        "sandbox",
                        "demo/",
                    )
                ):
                    role = "test, archive or prototype candidate"
                elif category == "output" or n.startswith(("play/", "dist/")):
                    role = "packaged candidate"
                out["roots"].append(
                    [str(base / n), "external independent candidate" if i else role]
                )
            out["files"].append([i, n, category])
        if i:
            if (
                "TownDemo.uproject" in names
                and "Source/TownDemo/Waterworks.cpp" in names
            ):
                out.setdefault("settlement", []).append(str(base))
                out["roots"] = [
                    [
                        p,
                        "production settlement (separate from campaign)"
                        if p == str(base / "TownDemo.uproject")
                        else role,
                    ]
                    for p, role in out["roots"]
                ]
                out["guidance"].append(
                    f"Separate settlement production root {base} (TownDemo.uproject, SourceArt and Content). Keep it in inventory with --extra. Campaign integration unverified."
                )
                finding(
                    "settlement-" + str(i),
                    2,
                    "intentional separate root",
                    base,
                    "A campaign-only scan omits settlement assets.",
                    "TownDemo.uproject and Source/TownDemo/Waterworks.cpp",
                    "Keep both roots in scope without merging packages.",
                    "Check settlement module and content separately.",
                )
            for n in sorted(names):
                if Path(n).name in ("Waterworks.cpp", "Waterworks.h"):
                    out["trace"].append(
                        [
                            str(base / n),
                            "external water implementation; reuse and campaign wiring unverified",
                        ]
                    )
            continue
        out["adapter"] = "generic"
        if (
            ".git" in [p.name for p in root.iterdir()]
            and ".git" not in exclude
            and not link(root / ".git")
        ):
            try:
                r = subprocess.run(
                    [
                        "git",
                        "--no-optional-locks",
                        "-C",
                        str(root),
                        "rev-parse",
                        "HEAD",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if not r.returncode:
                    out["revision"] = r.stdout.strip()
                    out["recent"] = subprocess.run(
                        [
                            "git",
                            "--no-optional-locks",
                            "-C",
                            str(root),
                            "log",
                            "-5",
                            "--format=%h %s",
                            "--",
                            "AGENTS.md",
                            "src",
                            "tools",
                            "tasks",
                            "outputs/SampleLevel/Source",
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf8",
                        errors="replace",
                        timeout=10,
                    ).stdout.splitlines()
            except (OSError, subprocess.TimeoutExpired):
                pass

        def read(n):
            if n not in names:
                return ""
            with (root / n).open(encoding="utf-8-sig", errors="replace") as f:
                return f.read(2000000)

        def trace(n, label, pattern=None):
            if n not in names:
                return False
            if pattern:
                for num, line in enumerate(read(n).splitlines(), 1):
                    if re.search(pattern, line):
                        out["trace"].append(
                            [str(root / n) + ":" + str(num), label, line.strip()[:240]]
                        )
                        return True
                return False
            out["trace"].append([str(root / n), label])
            return True

        prefix = "outputs/SampleLevel/"
        if prefix + "SampleBlockout.uproject" in names:
            out["adapter"] = "Unreal Sample Level"
            out["guidance"] += [
                "Campaign input "
                + prefix
                + "SampleBlockout.uproject. Code in "
                + prefix
                + "Source/SampleBlockout. Keep work/ audit copies separate.",
                "Use assets/ for authored art, outputs/SampleLevel/Content/ for imported assets. Proposed test maps under Content/Tests in the campaign only. Exclude them from shipping maps.",
            ]
            out["guidance"].append(
                "Read outputs/SampleLevel/AGENTS.md, tasks/plan.md and tasks/todo.md for the live scope. Keep loose route tables in ProjectDir per the module build rules. A package match alone cannot prove route execution."
            )
            trace("AGENTS.md", "campaign selection", "active Unreal")
            trace(prefix + "Config/DefaultEngine.ini", "startup map", "GameDefaultMap")
            trace("work/PlayAudit/package.ps1", "historical cook selection", r"\$maps=")
            for n in sorted(names):
                if n.startswith(prefix + "Source/") and n.endswith(".Build.cs"):
                    for rel in re.findall(
                        r'RuntimeDependencies\.Add\(\s*"\$\(ProjectDir\)/([^"]+)"\s*,\s*StagedFileType.NonUFS',
                        read(n),
                    ):
                        src = prefix + rel
                        trace(n, "NonUFS dependency", re.escape(rel))
                        targets = [
                            t
                            for t in names
                            if t.endswith("/SampleBlockout/" + rel)
                            and "/Package/" in t
                        ]
                        checks = {
                            t: (
                                "same"
                                if src in names
                                and digest(root / src) == digest(root / t)
                                else "different or source absent"
                            )
                            for t in targets
                        }
                        finding(
                            "route-" + rel,
                            1
                            if src not in names or "same" not in checks.values()
                            else 3,
                            "missing input or excluded"
                            if src not in names
                            else "staging observation",
                            root / src,
                            "Loose walkthrough table selected by map. Runtime use unverified.",
                            {
                                "rule": n,
                                "source_in_scan": src in names,
                                "historical_packages": checks,
                            },
                            "Keep at ProjectDir. Resolve missing inputs and restage mismatches before relying on this package.",
                            "Compare SHA256 in a fresh stage, then exercise each route and log the actual load separately.",
                        )
                if n.startswith(prefix + "Source/") and n.endswith("SampleWalk.cpp"):
                    trace(n, "runtime selection only", "SampleWalk.csv")
            trace(
                prefix + "Source/SampleBlockout/Tests/ExampleAutomationTests.cpp",
                "automation fixture",
            )
            finding(
                "layout",
                3,
                "owner choice",
                root / prefix / "Source/SampleBlockout/Gameplay",
                "Sample Level logic spans several includes.",
                "See source inventory and package trace.",
                "Only group related files if it improves navigation. Keep the module and assets stable.",
                "Update include paths on an isolated copy, build, run automation, cook and compare saves.",
            )
            for line in read("tasks/todo.md").splitlines():
                if line.startswith('& "$engine/') and (
                    "Build.bat" in line or "RunTests Frontier" in line
                ):
                    out["commands"].append(
                        "tasks/todo.md from outputs/SampleLevel with its engine, project and run variables: "
                        + line
                    )
            if trace(
                "work/WorkbenchTrial/capture.py", "disposable capture", "RecordWalk"
            ):
                out["commands"].append(
                    "python work/WorkbenchTrial/capture.py only with a fresh capture directory. Preserve prior evidence."
                )
            n = prefix + "Source/SampleBlockout/Gameplay/SampleLevelStory.cpp"
            if trace(n, "wheel state", "Flow|[Ww]ater"):
                finding(
                    "wheel",
                    2,
                    "owner choice",
                    root / n,
                    "Players may miss where the water goes.",
                    "Historical wheel capture and story state. No comprehension test.",
                    "Review a receiving cue or narrow the claim before changing code.",
                    "Observe unaided from behind and side-on before the completion label.",
                )
        if "loop.project.json" in names and "tools/build.cjs" in names:
            out["adapter"] = "Loop"
            for n, label, pattern in [
                ("tools/build.cjs", "module inputs", "project.modules ="),
                ("tools/build.cjs", "main scene", "scene.script"),
                ("tools/export.cjs", "packaging", "buildOutput|release"),
                ("phone/web/prepare.mjs", "mobile inputs", "assets/index.html"),
                ("src/levels.js", "code-authored shipping levels", "function |const "),
                ("src/rules.js", "turn resolution", "function act"),
                ("src/main.js", "test hooks", "globalThis.puzzleMadness ="),
                ("src/main.js", "durable write", "const keep"),
                ("src/main.js", "delayed result", "finishLevel"),
                ("tools/film.cjs", "capture fixture", "puzzleMadness"),
                ("tools/test-levels.cjs", "simulation fixture", "require"),
            ]:
                trace(n, label, pattern)
        if out["adapter"] == "Loop":
            finding(
                "layout",
                3,
                "owner choice",
                root / "archive",
                "Historical scripts may be mistaken for current sources.",
                "tools/build.cjs loads src, not archive.",
                "Consider documenting history under docs if maintainers find it confusing. Preserve versions and links.",
                "Check README links and compare generated modules in an isolated copy.",
            )
            for n in sorted(names):
                if n.startswith("src/") and Path(n).stem.startswith(
                    ("pictures", "samples")
                ):
                    trace(n, "generated runtime module")
            for file, command in [
                ("build.cjs", "node tools/build.cjs"),
                ("test-levels.cjs", "node tools/test-levels.cjs 1 300"),
                ("export.cjs", "node tools/export.cjs web <new-path>"),
                (
                    "shots.cjs",
                    "node tools/shots.cjs <exported-index.html> <empty-folder>",
                ),
            ]:
                if "tools/" + file in names:
                    out["commands"].append(command)
            out["guidance"] += [
                "Edit src/ before regenerating loop.project.json. Put editable models in models/ and sounds in sounds/. Generated pictures and samples feed src/. Keep test fixtures under tools/ separate from shipping src/levels.js."
            ]
            if "finishLevel()" in read("src/main.js") and "function act" in read(
                "src/rules.js"
            ):
                main = read("src/main.js")
                direct = all(
                    x in main
                    for x in (
                        "book(); return true",
                        "function book()",
                        "save.coins += play.reward.coins; keep()",
                        "game.save('progress'",
                    )
                )
                finding(
                    "win",
                    2 if direct else 1,
                    "runtime check required"
                    if direct
                    else "source risk; check prior evidence",
                    root / "src/main.js",
                    "Can a win survive an interruption without a second reward?"
                    if direct
                    else "Check when a winning action reaches storage.",
                    "Current act calls book before returning. The reward path calls keep. Earlier losses are historical."
                    if direct
                    else "Trace the rule result through finishLevel and keep. This scan did not run the game.",
                    "Check the existing commit before proposing any change."
                    if direct
                    else "Locate the first durable write and check for duplicates.",
                    "Kill on a disposable winning turn before the card and compare progress and reward on two relaunches.",
                )
            for n in sorted(names):
                if n.endswith("/SHA256SUMS.txt"):
                    missing = [
                        t
                        for t in sorted(names)
                        if Path(t).parent == Path(n).parent
                        and t.endswith((".apk", ".zip"))
                        and Path(t).name not in read(n)
                    ]
                    if missing:
                        finding(
                            "checksums-" + Path(n).parent.name,
                            2,
                            "confirmed coverage gap",
                            root / n,
                            "Release files cannot be checked against this list.",
                            missing,
                            "Add omitted packages to the release checksum step.",
                            "Recompute each file and compare the published list.",
                        )
        if "game.json" in names and trace(
            "Tools/build.py", "selected scene only", "Scenes"
        ):
            out["adapter"] = "web"
            out["commands"] = [
                "python Tools/build.py Test",
                "python Tools/build.py Ship",
            ]
            out["guidance"] = [
                "Read PRODUCTION.md and PATHS.md. Editable art in Editable/, new test levels in Scenes/Test/, shipping in Scenes/Ship/."
            ]
            if trace("Tools/test.cjs", "circuit and reset fixture", "circuit"):
                out["commands"].extend(
                    [
                        "node Tools/test.cjs",
                        "Open Builds/Ship/index.html in the browser. Keep Builds/Pass1 and Builds/Pass2 as versioned review copies.",
                    ]
                )
            if trace("Tools/check.cjs", "presented browser checks", "--present"):
                out["commands"].append(
                    "node Tools/check.cjs <new-evidence-name> --present after building both targets"
                )
            finding(
                "packaging",
                3,
                "verification",
                root / "Tools/build.py",
                "Test scene leakage",
                "Build selects one target.",
                "Keep separate build folders.",
                "Play both targets and check the other scene is absent.",
            )
        guides = [
            n
            for n in names
            if n.lower().endswith("agents.md") and Path(n).name.lower() == "agents.md"
        ]
        out["instructions"] = sorted(guides)
        out["conflicts"] = []
        out["instruction_hashes"] = {n: digest(root / n) for n in guides}
        for n in guides:
            for line in read(n).splitlines():
                if re.search(
                    r"(never|do not|must not|disable|ignore)[^.]{0,60}\b(workbench|agents\.md|project_brief|capture screenshots)|(?:only|always) use .*(?:engine|project root)",
                    line,
                    re.I,
                ):
                    out["conflicts"].append(
                        [n, line, "Keep local rule and reconcile before applying."]
                    )
        for n in sorted(names):
            if (
                n.endswith(".umap")
                and n.startswith(prefix + "Content/")
                and "/Game/" + n[len(prefix + "Content/") : -5]
                in read("work/PlayAudit/package.ps1")
            ):
                trace(n, "audit cook list")
        if out["adapter"] == "generic":
            out["guidance"] = [
                "Read scoped instructions first. Ownership, placement, build and test commands remain open pending manifest verification."
            ]
        if out["adapter"] == "generic":
            projects = [n for n in names if n.endswith(".uproject") and "/" not in n]
            if len(projects) == 1:
                out["adapter"] = "Unreal"
                out["engine_inputs"] = projects + ["Config/DefaultEngine.ini"]
                out["guidance"] = [
                    f"Project {projects[0]}. Edit modules in Source and imported packages through the Content Browser. Check Config/DefaultEngine.ini and the cook list before choosing maps."
                ]
                trace(projects[0], "engine association", "EngineAssociation")
                trace("Config/DefaultEngine.ini", "startup map", "GameDefaultMap")
                for n in sorted(names):
                    if n.endswith(".Build.cs") and n.startswith("Source/"):
                        out["engine_inputs"].append(n)
                        for rel in re.findall(
                            r'RuntimeDependencies.Add\(\s*"\$\(ProjectDir\)/([^"]+)"',
                            read(n),
                        ):
                            found = rel in names
                            finding(
                                "input-" + str(len(out["findings"])),
                                2 if found else 1,
                                "declared input" if found else "unresolved input",
                                rel,
                                "Staging requires this project-relative path.",
                                n,
                                "Keep the declared path or revise the module rule.",
                                "Inspect target manifest and exercise packaged consumer.",
                            )
                finding(
                    "manifest",
                    2,
                    "verify active target",
                    projects[0],
                    "A default map alone does not determine cook selection.",
                    out["engine_inputs"],
                    "Review the selected target and project packaging configuration.",
                    "Open the startup map in a packaged candidate.",
                )
            elif "package.json" in names:
                import json

                try:
                    scripts = json.loads(read("package.json")).get("scripts", {})
                    out["commands"] = [
                        f"npm run {k} (declared only, inspect script before execution)"
                        for k in ("build", "test", "dev", "start")
                        if k in scripts
                    ]
                    trace("package.json", "declared npm entry points", "scripts")
                except (ValueError, AttributeError, TypeError):
                    out["guidance"].append(
                        "Unreadable package scripts. Inspect package.json."
                    )
        if not out["roots"]:
            finding(
                "ownership",
                2,
                "owner choice",
                root,
                "No production manifest identified.",
                "No recognized marker inside scan.",
                "Confirm the active root and build recipe.",
                "Trace one scene into a build.",
            )
        if guides and "AGENTS.md" not in guides:
            out["guidance"].append("Review nested scopes before editing.")
    if (
        (root / "game.json").is_file()
        and (root / "PATHS.md").is_file()
        and (root / "PRODUCTION.md").is_file()
        and not (root / "Tools/test.cjs").exists()
    ):
        import starter, json

        try:
            cfg = json.loads(safe(root / "game.json").read_text(encoding="utf8"))
            if "boundary" in cfg and "milestone" in cfg:
                out["commands"] = [starter.layout(cfg)[2]]
                out["guidance"] = [
                    "See PATHS.md and PRODUCTION.md for authoring, tests and packaging."
                ]
        except (ValueError, TypeError, KeyError, AttributeError):
            pass
    if out["adapter"] == "Unreal Sample Level":
        out["guidance"].append(
            "Gear chain: assets/Props/Gear_Compass → outputs/SampleLevel/Content/Props/Gear_Compass → ExampleCharacter.cpp and ExampleHUD.cpp. See tasks/todo.md and outputs/Example - Gear Waking Review.png. Capture at player distance. Pass an isolated -UserDir for all trial launches."
        )
        out["commands"] = [c for c in out["commands"] if "capture.py" not in c]
        if (root / "work/WB03/Play.cmd").is_file():
            out["commands"].append(
                "Isolated review only, from the repository root: .\\work\\WB03\\Play.cmd (disposable PlayTrial profile, wrapper not independently launched)."
            )
    if out["adapter"] == "Loop":
        if "book(); return true" in read("src/main.js") and "function book()" in read(
            "src/main.js"
        ):
            out["guidance"].append(
                "Trace act → book → keep → game.save in src/main.js. Check the booked guard before adding any save. Use a disposable emulator and compare progress before the win card and after two relaunches."
            )
        else:
            out["guidance"].append(
                "Trace act through the reward path and keep to game.save in src/main.js. Use only a disposable emulator and compare progress after two relaunches."
            )
    if (
        not out["commands"]
        and (root / "PATHS.md").is_file()
        and (root / "PRODUCTION.md").is_file()
        and (root / "game.json").is_file()
        and out["adapter"] == "generic"
    ):
        out["guidance"] = [
            "Read PRODUCTION.md and PATHS.md before authoring. Engine initialization unverified."
        ]
    out["findings"].sort(key=lambda f: f["priority"])
    if not out["findings"]:
        finding(
            "scope",
            3,
            "owner choice",
            root,
            "Root ownership unconfirmed.",
            out["roots"],
            "Confirm the manifest and shipping scope.",
            "Trace a clean build from inputs.",
        )
    out["legend"] = (
        "Rows = root index (0 primary, then extra roots), relative path, inferred category. Ownership unknown unless traced. Skipped paths were not inspected."
    )
    return out
