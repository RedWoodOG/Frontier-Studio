"""Apply a reviewed include-only refactor to an isolated source tree."""
from pathlib import Path
import hashlib,json,re,tempfile,os
import survey

def run(scan,plan,base):
    root=survey.safe(scan["root"])
    parent=survey.safe(base/'rehearsals')
    parent.mkdir(exist_ok=True)
    if parent.is_relative_to(root):raise ValueError("Rehearsals require a separate workspace")
    def target(folder,n):
        dest=survey.safe(folder/n)
        if not dest.is_relative_to(folder) or not n.startswith("outputs/SampleLevel/Source/"):
            raise ValueError("Outside the reviewed source tree")
        return dest
    moves=plan['moves']
    if len(moves)!=7 or set(moves)-set(scan['files']):raise ValueError('Check the seven original sources.')
    if plan['automation']:raise ValueError('Review active script changes before this source-only rehearsal.')
    run=Path(tempfile.mkdtemp(dir=parent,prefix='SampleLevel-'))
    before=run/'original'
    after=run/'candidate'
    restore=run/'restored'
    digests={}
    for n,meta in scan['files'].items():
        src=target(root,n)
        body=src.read_bytes()
        normalized=body.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
        if hashlib.sha256(normalized.encode()).hexdigest()!=meta['hash']:raise ValueError("Changed since review: "+n)
        out=target(before,n)
        out.parent.mkdir(exist_ok=True,parents=True)
        out.write_bytes(body)
        digests[n]=hashlib.sha256(body).hexdigest()
    for n in scan['files']:
        body=target(before,n).read_bytes()
        dst=target(restore,n)
        dst.parent.mkdir(exist_ok=True,parents=True)
        dst.write_bytes(body)
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=digests[n]:raise ValueError("Restore mismatch")
        lines=body.splitlines(True)
        for path,line,new in plan['includes']:
            if path!=n:continue
            lines[line-1],count=re.subn(rb'(^\s*#include\s*")[^"]+(")',lambda m:m[1]+new.encode()+m[2],lines[line-1])
            if count!=1:raise ValueError("Expected quoted include at "+path)
        dst=target(after,moves.get(n,n))
        dst.parent.mkdir(exist_ok=True,parents=True)
        with dst.open('xb') as f:f.write(b''.join(lines))
    for source,line,dependency in scan['links']:
        path=target(after,moves.get(source,source))
        value=path.read_text('utf-8-sig').splitlines()[line-1]
        match=re.match(r'\s*#include\s+"([^"]+)"',value)
        expected=target(after,moves.get(dependency,dependency))
        if not match or Path(os.path.abspath(path.parent/match[1]))!=expected or not expected.is_file():raise ValueError("Cannot confirm include "+value)
    report=dict(root=str(run),stamp=scan['stamp'],moves=moves,edits=plan['includes'],restored=len(digests),links=len(scan['links']),hashes=digests,limits='Source rehearsal only. No engine build, asset validation, gameplay or live edits.')
    (run/'report.json').write_text(json.dumps(report,indent=2),'utf8')
    return dict(path=str(run/'report.json'),restored=len(digests),links=len(scan['links']),moves=len(moves),edits=len(plan['includes']))

