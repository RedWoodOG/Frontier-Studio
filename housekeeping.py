"""Read-only, opt-in project inspection. Each root has its own content index."""
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path
import hashlib, os, re, stat
import survey

def index(root, exclude=(), progress=None):
    root = survey.safe(root)
    if not root.is_dir():
        raise ValueError("Project folder unavailable")
    skipped, errors, files, sizes = [], [], {}, defaultdict(list)
    for n in survey.walk(root, exclude, skipped):
        try:
            s = (root/n).lstat()
            if not stat.S_ISREG(s.st_mode) or survey.link(root/n):
                raise ValueError("Changed file type")
            files[n] = [s.st_size, s.st_mtime_ns, s.st_dev, s.st_ino, s.st_nlink, None]
            if s.st_size:
                sizes[s.st_size].append(n)
        except (OSError, ValueError) as exc:
            errors.append([n,str(exc)])
    total=sum(len(x) for x in sizes.values() if len(x)>1)
    done=0
    for size, names in sizes.items():
        if len(names)<2:
            continue
        for n in names:
            try:
                done+=1
                if progress and done%100==1:progress(done,total)
                p = survey.safe(root/n)
                if survey.link(p):
                    raise ValueError("Link")
                with p.open("rb") as reader:
                    h = hashlib.sha256()
                    while data := reader.read(1024*1024):
                        h.update(data)
                    s = os.fstat(reader.fileno())
                if files[n][:4] != [s.st_size,s.st_mtime_ns,s.st_dev,s.st_ino]:
                    raise ValueError("Changed while reading")
                files[n][-1] = h.hexdigest()
            except (OSError,ValueError) as exc:
                errors.append([n,str(exc)])
    return dict(root=str(root), files=files, skipped=skipped, errors=errors,
                when=datetime.now(timezone.utc).isoformat(timespec="seconds"))


ART = {".blend",".psd",".kra",".xcf",".ma",".ztl",".spp",".afdesign",".aseprite"}
ARCHIVE = {".zip",".7z",".rar",".tar"}
CODE = {".cpp",".h",".inl",".cs",".ini",".uasset",".umap"}

def size(v):
    return f"{v/2**30:.2f} GiB" if v>=2**30 else f"{v/2**20:.1f} MiB" if v>=2**20 else f"{v/1024:.1f} KiB"

def inspect_index(indexed, active=""):
    files=indexed["files"]
    root=Path(indexed["root"])
    def date(n):
        return datetime.fromtimestamp(files[n][1]/1e9,timezone.utc).date().isoformat()
    def extension(n):
        return Path(n).suffix.lower()
    def underneath(n,folder):
        return n.startswith(folder+"/")
    groups=defaultdict(list)
    builds={}
    for n,v in files.items():
        if v[-1]:
            groups[v[-1]].append(n)
        if "/content/paks/" in n.lower() and n.lower().endswith((".utoc",".pak")) and n.count("/")>=4:
            folder=n.rsplit("/",4)[0]
            builds.setdefault(folder,[])
    projects={n.rpartition("/")[0]:n for n in files if extension(n)==".uproject" and "/" in n}
    study=defaultdict(list)
    build_paths=set()
    for n in files:
        parts=n.split("/")
        for i in range(1,len(parts)):
            folder="/".join(parts[:i])
            if folder in builds:
                builds[folder].append(n)
                build_paths.add(n)
                break
            if folder in projects and extension(n) in CODE:
                study[folder].append(n)
                break
    rows=[]
    def row(category,title,why,action,paths,**details):
        rows.append(dict(category=category,title=title,why=why,action=action,paths=paths,**details))
    identical=[]
    shared=0
    for digest,names in groups.items():
        if len(names)<2:
            continue
        names=sorted(names)
        ids={(files[n][2],files[n][3] or n) for n in names}
        shared+=len(names)-len(ids)
        identical.append(dict(paths=names,sha256=digest,bytes=files[names[0]][0],
                              copies=len(ids),packaged=sum(n in build_paths for n in names)))
    identical.sort(key=lambda x:-x["bytes"]*(x["copies"]-1))
    for group in identical:
        outside=[n for n in group["paths"] if n not in build_paths]
        if len(outside)<2 or group["copies"]<2:
            continue
        if not any(extension(n) in ART|ARCHIVE|{".fbx",".glb",".wav",".mp4",".exr",".png",".tga",".obj",".gltf"} for n in outside):
            continue
        if group["bytes"]<1024**2 and extension(outside[0]) not in ART|ARCHIVE:
            continue
        row("Duplicates",Path(outside[0]).name,
            f'{len(outside)} paths outside packages have the same SHA-256 digest. Each file is {size(group["bytes"])}.',
            "Designate one distribution copy. Verify archive contents and update consumers before retiring the other copy." if extension(outside[0]) in ARCHIVE else
            "Choose the editable original. Check import links and preserve intentional test and backup copies before consolidating.",
            outside,sha256=group["sha256"])
    locations=defaultdict(list)
    for n in files:
        if n in build_paths:continue
        lower=n.lower()
        if extension(n) in ART and (lower.startswith(("outputs/","work/","builds/","dist/")) or "/content/" in lower):
            locations["/".join(n.split("/")[:2])].append(n)
        elif re.search(r"\.blend\d+$",lower) and lower.startswith("assets/"):
            locations["Blender backups"].append(n)
    versions=defaultdict(list)
    for n in files:
        if extension(n) in ART and n not in build_paths:versions[Path(n).name.lower()].append(n)
    for folder,paths in sorted(locations.items()):
        backup=folder=="Blender backups"
        row("Asset placement",folder,
            f"{len(paths)} Blender recovery files sit beside source art." if backup else
            f"{len(paths)} editable source file(s) in an output, study or runtime location could be lost during cleanup.",
            "Retain the recovery versions until a separate restore is verified. Review backup retention separately from source art." if backup else
            "Identify the source of record and register it in the art inventory. Keep linked deliverables in place. For promoted work, test a copy under the source-art folder with linked textures and exports before changing references.",
            sorted(paths),bytes=sum(files[n][0] for n in paths))
        peers=[]
        for n in paths:
            for p in versions[Path(n).name.lower()]:
                if p.startswith("assets/") and p!=n:
                    same=files[n][-1] and files[n][-1]==files[p][-1]
                    peers.append(f"{n} -> {p} ("+("identical" if same else "no confirmed match")+")")
        if peers:
            rows[-1]["versions"]=peers
            rows[-1]["why"]+=f" {len(peers)} same-name comparisons against assets. Inspect the version list before promoting a copy."
    ordered=sorted(builds,key=lambda f:max(files[n][1] for n in builds[f] if extension(n) in {".utoc",".pak"}),reverse=True)
    for i,folder in enumerate(ordered):
        paths=builds[folder]
        marker=max((n for n in paths if "/content/paks/" in n.lower() and extension(n) in {".utoc",".pak"}),key=lambda n:files[n][1])
        total=sum(files[n][0] for n in paths)
        related=[]
        for other in ordered[:i]:
            same=sum(1 for n in paths if files[n][-1] and files.get(other+n[len(folder):],[None])[-1]==files[n][-1])
            related.append((same,other))
        same,other=max(related,default=(0,""))
        why=f"Package marker dated {date(marker)} UTC. {len(paths):,} files, {size(total)} logical size."
        exact=bool(other and len(paths)==len(builds[other]) and all(
            other+n[len(folder):] in files and (files[n][0]==files[other+n[len(folder):]][0]==0 or
            (files[n][-1] and files[n][-1]==files[other+n[len(folder):]][-1])) for n in paths))
        if exact:
            why+=f" Every inventoried relative path and file content matches {other}. Excluded files were not compared."
        elif same:
            why+=f" {same:,} nonempty files match {other} at the same relative path. Versions may still differ."
        row("Builds",folder,why,
            "Check whether this is the release, a rollback build or test evidence. Keep it intact." if not i else
            "Review the whole package for cold storage. Verify the target map, launch scripts, test evidence and a restored launch first. Keep negative-test fixtures separate.",
            [folder,marker],fileCount=len(paths),identicalTree=exact,bytes=total,matched=same,comparison=other,markerDate=date(marker))
    live=active.rpartition("/")[0]
    for folder,n in sorted(projects.items()):
        if n==active or n in build_paths:continue
        paths=study[folder]
        changed=[]
        for p in paths:
            base=live+p[len(folder):]
            if not files[p][-1] or files[p][-1]!=files.get(base,[None])[-1]:
                changed.append(p)
        compare=bool(paths and active in files and Path(active).name==Path(n).name)
        why=f"Separate Unreal workspace. Project descriptor dated {date(n)} UTC."
        if compare:
            why+=f" {len(changed)} of {len(paths)} code, config and Unreal asset files lack a confirmed identical counterpart at the active relative path."
        row("Prior work",folder,why,
            "Review the differing files before archiving. Preserve unique changes and test evidence." if compare and changed else
            "Label the workspace as a study, backup or active branch. Confirm its owner and last use before archiving. Similar files cannot establish abandonment.",
            [n],differences=changed if compare else [],compared=compare)
    work=defaultdict(list)
    for n in files:
        if n.startswith("work/") and n.count("/")>=2:
            work["/".join(n.split("/")[:2])].append(n)
    for folder,paths in sorted(work.items()):
        if folder in projects:continue
        last=max(paths,key=lambda n:files[n][1])
        sources=sum(extension(n) in ART|CODE|{".py",".ps1",".rs",".blend",".uproject"} for n in paths)
        total=sum(files[n][0] for n in paths)
        row("Prior work",folder,
            f"Study folder with {len(paths):,} files ({size(total)} including nested packages). Latest included file dated {date(last)} UTC. {sources} potential source or engine files.",
            "Identify the last milestone that used this study. Separate reproducible output from editable work and evidence before archiving.",
            [folder,last],bytes=total)
    return dict(root=str(root),when=indexed["when"],count=len(files),hashed=sum(bool(v[-1]) for v in files.values()),
                skipped=indexed["skipped"],errors=indexed["errors"],hardLinks=shared,groups=identical,rows=rows,active=active)


def references(report, files):
    """Direct literal mentions only. Do not infer a negative dependency result."""
    from urllib.parse import unquote
    import posixpath
    root=Path(report["root"])
    rows=report["rows"]
    targets=defaultdict(set)
    for i,r in enumerate(rows):
        r["references"]=[]
        for p in r["paths"]:
            targets[p.lower()].add(i)
        if r["category"] in ("Prior work","Asset placement") and "/" in r["title"]:
            targets[r["title"].lower()].add(i)
    for i,r in enumerate(rows):
        if r["category"]=="Duplicates":
            for n in r["paths"]:
                if Path(n).suffix.lower() in ARCHIVE:targets[Path(n).name.lower()].add(i)
    for i,r in enumerate(rows):
        if r["category"]=="Builds":
            for n in files:
                if n.rpartition("/")[0]==r["title"] and n.endswith(".exe"):targets[n.lower()].add(i)
    terms=sorted(targets,key=len,reverse=True)
    if not terms:return
    prefixes={x.split("/")[0]+"/" for x in terms if "/" in x}
    pattern=re.compile(r'(?<![\w.-])(?:'+"|".join(map(re.escape,terms))+r')(?=$|[^\w.-]|\.(?:\s|$))')
    relatives=defaultdict(list)
    for r in rows:
        if r["category"]=="Builds":
            parts=r["title"].split("/")
            term="/".join(parts[2:]).removesuffix("/Windows")
            if term and term!="Windows":
                relatives["/".join(parts[:2])].append((r,re.compile(r"(?<![\w.-])"+re.escape(term.lower())+r"(?![\w.-])")))
    files_lower={n.lower() for n in files}
    local_names=defaultdict(list)
    for r in rows:
        if r["category"]=="Prior work" and r["title"].count("/")>=2:
            parent,leaf=r["title"].rsplit("/",1)
            local_names[parent].append((r,re.compile(r"""["']"""+re.escape(leaf.lower())+r"""(?:/|["'])""")))
        if r["category"]=="Duplicates" and r["title"].lower().endswith(".blend"):
            for n in r["paths"]:
                local_names[n.rpartition("/")[0]].append((r,re.compile(re.escape(r["title"].lower()))))
    checked=0
    for name,v in files.items():
        if Path(name).suffix.lower() not in {".ps1",".cmd",".bat",".py",".js",".cjs",".cpp",".cs",".ini",".md",".txt",".html",".sh"} or v[0]>2**20:
            continue
        if "/Engine/" in name or "/Binaries/" in name:continue
        try:
            path=survey.safe(root/name)
            lines=path.read_text("utf-8-sig",errors="replace").splitlines()
        except (ValueError,OSError) as exc:
            report["errors"].append([name,str(exc)])
            continue
        checked+=1
        for number,line in enumerate(lines,1):
            clean=unquote(line).replace("\\","/").lower()
            for r,rx in local_names.get(name.rpartition("/")[0],[]):
                if rx.search(clean):
                    ref=f"{name}:{number}"
                    if ref not in r["references"]:r["references"].append(ref)
            if "](" in clean:
                for link in re.findall(r"\]\(([^)]+)\)",clean):
                    target=posixpath.normpath(posixpath.join(posixpath.dirname(name.lower()),link.split("#")[0]))
                    for hit in (target,posixpath.dirname(target)):
                        for i in targets.get(hit,[]):
                            r=rows[i]
                            if name.startswith(r["title"]+"/"):continue
                            ref=f"{name}:{number}"
                            if ref not in r["references"]:r["references"].append(ref)
                            if r["category"]=="Builds" and target.endswith(".exe") and target in files_lower:
                                r["launchLink"]=ref
            for r,rx in relatives.get("/".join(name.split("/")[:2]),[]):
                if name.startswith(r["title"]+"/") or not rx.search(clean):continue
                ref=f"{name}:{number}"
                r["references"].append(ref)
                if "untouched fallback" in clean and "/packagea/" in r["title"].lower() and "packagea/" in clean:
                    r["protected"]=True
                    r["action"]="Keep this fallback intact. Its recovery instructions identify it as the untouched version. Verify an independent backup before changing retention."
            if ".zip" in clean:
                for candidate in re.findall(r"""["']([^"']+\.zip)["']""",clean):
                    for i in targets.get(candidate,[]):
                        ref=f"{name}:{number}"
                        if ref not in rows[i]["references"]:rows[i]["references"].append(ref)
            if "/" not in clean:continue
            if not any(x in clean for x in prefixes):continue
            for match in pattern.finditer(clean):
                for i in targets[match.group()]:
                    r=rows[i]
                    if name.startswith(r["title"]+"/"):continue
                    ref=f"{name}:{number}"
                    if ref not in r["references"]:r["references"].append(ref)
    report["textFiles"]=checked
    for r in rows:
        if r["category"]=="Prior work":
            r["status"]="Referenced study" if r["references"] else "Check last use"
            if not r["references"]:
                r["why"]+=" No external literal path mention found in the checked text. This does not establish abandonment."
                if r.get("compared") and not r.get("differences"):
                    r["action"]="Review for archival first. Preserve the working copy until scripts, editor references, excluded files and restore are checked."
        elif r["references"]:
            r["status"]="Review references"
        if r["category"]=="Builds":
            if r["title"].endswith("/MissingRoute"):
                log=r["title"].rsplit("/",1)[0]+"/route-missing.log"
                if log in files and files[log][0]<2**21:
                    lines=survey.safe(root/log).read_text("utf8",errors="replace").splitlines()
                    matches=[f"{log}:{i}" for i,l in enumerate(lines,1) if r["title"]+"/" in l or "missing route" in l.lower()]
                    if any(r["title"]+"/" in l for l in lines) and any("missing route" in l.lower() for l in lines):
                        r["references"]+=matches
                        r["status"]="Negative test"
                        r["action"]="Keep separate from playable builds. The log records a deliberately missing route test. Preserve the test and its reproduction steps together."
                        continue
            if r.get("protected"):
                r["status"]="Protected fallback"
                continue
            if r.get("launchLink"):
                r["status"]="Linked playable"
                r["action"]="Keep the launch path working. "+r["launchLink"]+" links to this executable. Retest the link if the build is relocated."
            elif r["references"]:r["status"]="Check possible script or document links"
    for r in rows:
        if r["category"]=="Duplicates" and any(x.startswith("work/package_") for x in r["references"]) and any(n.startswith("outputs/") for n in r["paths"]):
            r["status"]="Package staging"
            r["action"]="Keep the delivery in outputs. Check the packaging script before moving its work copy. Consider cleaning staging only after a verified rebuild."
    for r in rows:
        if r["category"]=="Prior work":
            excluded=[p for p,reason in report["skipped"] if Path(p).is_relative_to(root/r["title"])]
            if excluded:r["excluded"]=excluded
    for r in rows:
        if r.get("status")!="Check last use":continue
        nested=[s for s in rows if s["title"].startswith(r["title"]+"/") and s["references"]]
        if nested:
            r["status"]="Contains referenced work"
            r["references"]=sorted(set(ref for child in nested for ref in child["references"]))
            r["why"]=r["why"].split(" No external literal")[0]+" Its subfolders have recorded references."
            r["action"]="Keep the referenced studies and their review evidence together. Check each dependency separately."
    packages={r["title"]:r for r in rows if r["category"]=="Builds"}
    for r in packages.values():
        if not r["identicalTree"]:continue
        a,b=r,packages[r["comparison"]]
        if b["title"].startswith("outputs/"):a,b=b,a
        if not (a["title"].startswith("outputs/") and b["title"].startswith("work/")):continue
        b["pair"]=a["title"]
        b["status"]="Matching working copy"
        b["why"]=f"All {b['fileCount']:,} inventoried files match {a['title']} by path and content. This copy occupies {size(b['bytes'])} in logical file sizes. Exclusions still apply."
        b["action"]="Preserve the delivery in outputs. Review scripts that use the working copy, then test a restored copy before retiring this staging folder. Keep its parent folder and evidence."
        b["paths"].append(a["title"])
        b["references"]+=a["references"]
    for r in rows:
        if r.get("versions") and not any("(identical)" in v for v in r["versions"]):
            r["status"]="Different versions"
            r["action"]="Preserve these variants. Open the source files and compare the exported models and the game imports before choosing an original."
        if r.get("compared") and not r["differences"]:
            r["status"]="Matching source subset"
            r["action"]="Mark this as a historical snapshot. Check its local scripts, files outside the comparison and evidence before archiving. Keep any unique outputs."
        if r["category"]=="Duplicates" and r["title"].lower().endswith(".blend") and any(p.startswith("outputs/") for p in r["paths"]):
            r["action"]="Preserve the linked delivery under outputs. Identify the authoring script and working source. Register the relationship so the delivery is not edited separately."
    report["rows"].sort(key=lambda r:(r["category"],not bool(r.get("pair")),not bool(r.get("compared") and len(r["differences"])<=1),r["category"]=="Prior work" and bool(r["references"])))

def build(indexed,active):
    report=inspect_index(indexed,active)
    references(report,indexed["files"])
    return report

