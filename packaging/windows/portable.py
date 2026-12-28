"""Package the public checkout on a clean x64 Windows Actions runner."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import sys
import zipfile

if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "win32":
    raise SystemExit("Run only on a clean hosted Windows runner")
version = "0.4.2"
out = Path("Frontier-Studio-" + version)
out.mkdir()
rt = out / "runtime"
rt.mkdir()
base = Path(sys.base_prefix)
assert sys.version_info[:2] == (3, 13) and sys.maxsize > 2**32
print(sys.version)
for name in ("python.exe", "pythonw.exe", "python3.dll", "python313.dll",
             "vcruntime140.dll", "LICENSE.txt"):
    shutil.copy2(base/name, rt)
for dll in base.glob("vcruntime140_*.dll"):
    shutil.copy2(dll, rt)
for part in ("DLLs", "tcl", "Lib"):
    shutil.copytree(base/part, rt/part, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", "site-packages", "sitecustomize.py", "usercustomize.py",
        "test", "tests", "ensurepip", "*.pdb"))
sp.check_call([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
               "--no-compile", "--no-deps", "--target", str(rt/"Lib/site-packages"),
               "Pillow==12.2.0"])
(rt/"python313._pth").write_text("DLLs\nLib\nLib/site-packages\n.\n..\n", encoding="ascii")
for name in sp.check_output(["git","ls-files"], text=True).splitlines():
    f = Path(name)
    if len(f.parts)!=1 or name.startswith("test_") or name=="owner_test.py":
        continue
    if f.suffix in {".py",".json",".tsv",".js",".html",".css",".svg",".txt",".md"}:
        shutil.copy2(f,out)
parser = Path("architecture-core/target/release/studio-architecture.exe")
(out/parser).parent.mkdir(parents=True)
shutil.copy2(parser, out/parser)
registry = Path(os.environ.get("CARGO_HOME", Path.home()/".cargo"))/"registry/src"
for file in registry.glob("*/*/LICENSE*"):
    if file.is_file():
        folder = out/"licenses"/file.parent.name
        folder.mkdir(parents=True,exist_ok=True)
        shutil.copy2(file,folder)
assert (out/"licenses").is_dir()
(out/"Start Frontier Studio.cmd").write_text(
    '@echo off\nsetlocal\ncd /d "%~dp0"\n'
    '"%~dp0runtime\\python.exe" -B -X utf8 "%~dp0start_studio.py" %*\n'
    'if errorlevel 1 pause\n',encoding="ascii")
shutil.copyfile("packaging/windows/START-HERE.txt",out/"START-HERE.txt")
with zipfile.ZipFile(f"frontier-studio-{version}-windows-x64.zip","x",zipfile.ZIP_DEFLATED) as z:
    for f in sorted(out.rglob("*")):
        if f.is_file():
            assert f.suffix.lower() not in {".sqlite3",".db",".key",".pyc",".log"}
            z.write(f)

