"""Fast text pass over git log -p: keep commits that delete a function definition and a call to it."""
import subprocess, sys, re, json
from collections import defaultdict
repo, base = sys.argv[1], sys.argv[2]
DEF = re.compile(rb"^\s*(?:export\s+)?(?:default\s+)?(?:(?:public|private|protected|static|final|async|abstract|readonly|override)\s+)*(?:function\*?\s+([\w$]+)|(?:const|let)\s+([\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:<[^>]*>\s*)?\(?|def\s+(\w+)|func\s+(?:\([^)]*\)\s*)?(\w+)|[\w<>\[\], .?]+\s(\w+)\s*\([^;]*\{\s*$)")
p = subprocess.Popen(["git","-C","/home/claude/repos/"+repo,"log","-p","-U0","--no-merges","--no-color","-M","--format=\x01%H","--diff-filter=MRD",f"{base}..HEAD","--","*.ts","*.tsx","*.js","*.jsx","*.go","*.py","*.java",":!*vendor/*"],stdout=subprocess.PIPE,bufsize=1<<20)
keep, sha, rd, ad, rl, big = [], None, set(), set(), [], 0
def flush():
    if sha and rd and big < 12000:
        d = rd - ad
        if d:
            blob = b"\n".join(rl)
            words = defaultdict(int)
            for w in re.findall(rb"[\w$]+(?=\s*[(<])|<([A-Z]\w+)", blob): pass
            for w in re.findall(rb"[A-Za-z_$][\w$]*", blob): words[w] += 1
            if any(words[x] >= 2 for x in d): keep.append(sha)
n = 0
for l in p.stdout:
    if l[:1] == b"\x01": flush(); sha = l[1:].strip().decode(); rd, ad, rl, big = set(), set(), [], 0; n += 1
    elif l[:1] == b"-" and l[:3] != b"---":
        big += 1
        if big < 12000:
            rl.append(l[1:]); m = DEF.match(l[1:])
            if m: rd.add(next(g for g in m.groups() if g))
    elif l[:1] == b"+" and l[:3] != b"+++":
        big += 1; m = DEF.match(l[1:])
        if m: ad.add(next(g for g in m.groups() if g))
flush()
json.dump(dict(base=base, n=n, keep=keep), open(f"/home/user/poc/pre_{repo}.json","w")); print(repo, n, len(keep))
