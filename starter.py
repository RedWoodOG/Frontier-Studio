"""A small, local browser target and a portable authoring layout."""

import json

BASE = {
    "Art/Concept": "authored concept studies",
    "References": "reference only",
    "Editable": "authored originals",
    "Runtime": "game-ready inputs",
    "Scenes/Test": "development levels",
    "Scenes/Ship": "shipping levels",
    "Tools": "build utilities",
    "Research": "sources and experiments",
    "Evidence": "captures and logs",
    "Builds": "generated packages",
    "Source": "authored code",
}
BUILDER = """import json,sys
from pathlib import Path
p=Path(__file__).resolve().parents[1]
target=sys.argv[1]
if target not in ("Test","Ship"):raise ValueError(target)
scene=json.loads((p/"Scenes"/target/"crossing.json").read_text(encoding="utf8"))
svg=(p/"Editable/beacon.svg").read_text(encoding="utf8")
(p/"Runtime/beacon.svg").write_text(svg,encoding="utf8")
html=(p/"Source/game.html").read_text(encoding="utf8").replace("@SCENE@",json.dumps(scene)).replace("@BEACON@",svg)
output=p/"Builds"/target
output.mkdir(exist_ok=True)
(output/"index.html").write_text(html,encoding="utf8")
print(output/"index.html")
"""
GAME = """<!doctype html><html lang=en><meta charset=utf-8><title>Beacon Run</title>
<style>body{background:#102434;color:#f3e5bc;text-align:center;font:20px system-ui;margin:9vh auto}
h1{letter-spacing:.08em}main{display:grid;grid-template-columns:repeat(5,1fr);gap:5px;max-width:460px;margin:auto}
button{font-size:24px;color:#fff;background:#21465b;border:1px solid #437183;border-radius:10px;aspect-ratio:1}
button:focus-visible{outline:3px solid coral}svg{width:65%}#reset{aspect-ratio:auto;padding:8px 24px}</style>
<h1>Beacon Run</h1><p>Use arrows or tap a neighboring tile. Reach the amber light.</p><main></main>
<p id=status role=status></p><button id=reset>Restart</button><script>
const scene=@SCENE@, field=document.querySelector('main'), label=document.querySelector('#status')
let at,steps
function draw(){field.replaceChildren();for(let i=0;i<25;i++){
let b=document.createElement('button');b.setAttribute('aria-label','Tile '+i)
b.innerHTML=at===i?'&#9679;':scene.goal===i?'@BEACON@':scene.rocks.includes(i)?'&#9650;':''
if(scene.rocks.includes(i))b.style.background='#101f2c'
b.onclick=()=>move(i);field.append(b)}
label.textContent=scene.name+' / '+(at===scene.goal?'Arrived in '+steps+' moves':steps+' moves')}
function move(i){if(at===scene.goal||i<0||i>=25||scene.rocks.includes(i))return
if(Math.abs(at%5-i%5)+Math.abs(Math.floor(at/5)-Math.floor(i/5))===1){at=i;steps++;draw()}}
document.onkeydown=e=>{let d={ArrowLeft:-1,ArrowRight:1,ArrowDown:5,ArrowUp:-5}[e.key];if(d){e.preventDefault();move(at+d)}}
document.querySelector('#reset').onclick=()=>{at=20;steps=0;draw()};document.querySelector('#reset').click()
</script></html>"""


def layout(c):
    for key in [
        "name",
        "engine",
        "platforms",
        "experience",
        "mode",
        "endpoint",
        "boundary",
        "milestone",
        "acceptance",
    ]:
        if not c.get(key):
            raise ValueError("Missing " + key)
    if c["mode"] == "narrative":
        if not c.get("conditions"):
            raise ValueError("Supply conditions needed to earn the ending or mark open")
    elif c["mode"] != "session" or not c.get("progression"):
        raise ValueError("Supply session progression or mark open")
    dirs = BASE.copy()
    files = {}
    engine = c["engine"].lower()
    if engine == "web" and c.get("template") == "blank":
        files = {
            "Tools/build.py": BUILDER.replace("crossing.json", "level.json"),
            "Source/game.html": "<!doctype html><title>Prototype</title><main>@BEACON@</main><script>const level=@SCENE@</script>",
            "Editable/beacon.svg": '<svg viewBox="0 0 20 20" xmlns="http://www.w3.org/2000/svg"><circle cx="10" cy="10" r="6"/></svg>',
            "Scenes/Test/level.json": '{"name":"Test"}',
            "Scenes/Ship/level.json": '{"name":"Ship"}',
        }
        init = "No initializer needed. Edit Source/game.html and Editable/beacon.svg. Tools/build.py imports the beacon through Runtime into the selected level. Run python Tools/build.py Test or python Tools/build.py Ship and open Builds/Test/index.html or Builds/Ship/index.html."
    elif engine == "web":
        files = {
            "Tools/build.py": BUILDER,
            "Source/game.html": GAME,
            "Editable/beacon.svg": '<svg viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg"><path fill="#ffd16a" d="M30 1L38 22 59 30 38 38 30 59 22 38 1 30 22 22Z"/></svg>',
        }
        for t, rocks in [("Test", [6, 7]), ("Ship", [6, 7, 8, 13, 16])]:
            files["Scenes/" + t + "/crossing.json"] = json.dumps(
                dict(name=t + " crossing", goal=4, rocks=rocks)
            )
        init = "No initializer needed. Run python Tools/build.py Test or python Tools/build.py Ship. Open Builds/Test/index.html or Builds/Ship/index.html. Editable/beacon.svg becomes Runtime/beacon.svg embedded in the selected crossing. Only the selected scene enters that output."
    else:
        init = c.get("initializer")
        dirs = {
            k: v
            for k, v in BASE.items()
            if k not in ("Source", "Scenes/Test", "Scenes/Ship", "Runtime")
        }
        if engine == "unreal":
            dirs.update(
                {
                    "Game/Source": "C++ modules created by the editor",
                    "Game/Content/Tests": "engine test maps",
                    "Game/Content/Ship": "engine shipping maps",
                    "Game/Content/Art": "imported assets",
                }
            )
            init = "Before creating content, use Unreal Project Browser > Games > Blank > C++ in a separate empty location. Name it Game. Merge its Game folder into Game/ without overwriting files. Import Editable art into Game/Content/Art and place it in a Tests map. Explicitly cook only Ship maps."
        elif engine == "loop":
            dirs.pop("Tools")
            dirs["tools"] = "build scripts and isolated verification fixtures"
            dirs.update(
                {
                    "src": "JS modules",
                    "tools/test": "test scenes outside shipping modules",
                    "src/levels": "main-game level definitions after export review",
                    "src/imports": "processed game inputs",
                    "models": "editable models",
                }
            )
            init = (
                init
                or "Create a new game in Loop Engine in an empty sibling. Open loop.project.json there and verify module/export rules before bringing authored files into that game."
            )
        else:
            dirs.update(
                {
                    "Source": "planned code",
                    "Runtime": "planned imports",
                    "Scenes/Test": "prototype levels",
                    "Scenes/Ship": "main levels",
                }
            )
        if not init:
            raise ValueError("Supply the exact custom initializer step in initializer")
        init = (
            "External initialization pending. "
            + init
            + " Start concepts in Art/Concept and originals in Editable. Confirm the engine manifest before import."
        )
    init += (
        " First concept goes in Art/Concept. Test the mechanic in "
        + next(k for k in dirs if k.lower().endswith(("/test", "/tests")))
        + ". Promote only reviewed content into "
        + next(k for k in dirs if k.endswith(("/Ship", "/levels")))
        + "."
    )
    # Optional owner additions cannot replace or rename engine inputs.
    import re
    from pathlib import PureWindowsPath

    for name, purpose in c.get("extra_folders", {}).items():
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,60}", name)
            or name != name.strip()
            or PureWindowsPath(name).is_reserved()
        ):
            raise ValueError("Choose a simple top-level folder name")
        if (
            name.lower() in {k.split("/")[0].lower() for k in dirs}
            or not isinstance(purpose, str)
            or not purpose.strip()
        ):
            raise ValueError("Use a unique additional folder and describe its purpose")
        dirs[name] = purpose
    labels = dict(
        experience="Intended experience",
        goal="Player goal",
        endpoint="Ending" if c["mode"] == "narrative" else "Session outcome",
        conditions="Work backward from the outcome",
        progression="Progression",
        boundary="Release goal",
        milestone="First playable milestone",
        acceptance="Checks",
        open="Open decisions",
        engine="Engine",
        platforms="Platforms",
        tools="Tools",
    )
    brief = ["# " + c["name"]]
    for k, label in labels.items():
        value = c.get(k) or "Open"
        if isinstance(value, list):
            value = "\n".join(
                ("- " if k != "conditions" else str(i) + ". ") + str(v)
                for i, v in enumerate(value, 1)
            )
        brief.append("## " + label + "\n\n" + str(value))
    files["PRODUCTION.md"] = "\n\n".join(brief + ["## First steps", init]) + "\n"
    files["PATHS.md"] = (
        "# Path map\n\n"
        + "\n".join("- " + k + " — " + v for k, v in dirs.items())
        + "\n\n"
        + init
        + "\n"
    )
    files["game.json"] = json.dumps(c, indent=2)
    return dirs, files, init
