"""Read-only triage of recorded occurrences. A hint never authorizes a move."""
from pathlib import Path
import re, hashlib
import survey

def classify(root,scan,choices):
    root=survey.safe(root)
    plan=scan['plan']
    names={Path(r['Current path']).name.casefold() for r in plan['operations'] if r['Operation']=='Move'}
    cache={}
    for i,raw in enumerate(plan['refs']):
        row=dict(index=i,original=raw,decision=choices.get(str(i)),candidate='Investigate',reason='Missing path or line number')
        match=re.match(r'^(.+?)(?::|\t|\()([0-9]+)\)?(?:[:\t ]|$)(.*)',raw.strip())
        if match:
            name,num,excerpt=match.groups()
            rel=Path(name.strip().strip('"').replace('\\','/'))
            num=int(num)
            row.update(file=str(rel),line=num)
            try:
                path=root/rel
                if not path.is_relative_to(root) or '..' in path.parts or ':' in str(path.relative_to(root)):
                    raise ValueError
                path=survey.safe(path)
                if path not in cache:
                    if path.suffix.lower() not in ('.py','.md','.txt','.ps1','.sh','.bat','.cmd','.cpp','.h','.inl','.js','.json','.cs','.csv','.log','.ts','.yml','.yaml','.html') or not path.is_file() or path.stat().st_size>4_000_000:
                        raise ValueError
                    body=path.read_bytes()
                    cache[path]=(body.decode('utf-8-sig').splitlines(),hashlib.sha256(body).hexdigest())
                lines,sha=cache[path]
                if not 0<num<=len(lines):raise ValueError
                current=lines[num-1].strip()
                row.update(sha256=sha)
                if not any(n in current.casefold() for n in names) or (excerpt.strip() and excerpt.strip()!=current):
                    row['reason']='Recorded match differs from current line'
                elif {'intermediate','saved','generated','deriveddatacache'} & {s.lower() for s in path.relative_to(root).parts}:
                    row.update(candidate='Generated',reason='Matching line under generated output. Locate its generator.')
                elif path.suffix.lower() in ('.md','.log','.txt','.html') and re.search(r'archive|retrospective|audit|history|records\d+',str(rel),re.I):
                    row.update(candidate='Historical',reason='Matching line in a record. Preserve the original wording unless this is a current instruction.')
                elif path.suffix.lower() in ('.ps1','.py','.sh','.cmd','.bat','.js','.ts'):
                    row.update(candidate='Script',reason='Matching script. Confirm the entry point or caller before marking active.')
                else:row['reason']='Line confirmed. Purpose needs review.'
            except (OSError,ValueError):row['reason']='Missing, unsafe, unsupported or changed source. Inspect manually.'
        yield row
