"""The diff check. Parses old and new file, never trusts what the agent says it did."""
import re,difflib,extract as X,client
IMPORT=re.compile(r"^\s*(import\b[^;]*?['\"][^'\"\n]+['\"];?|from\s+\S+\s+import\s+(\([^)]*\)|.*))",re.M)
FOLLOWS_IMPORTS=("typescript","python","java")   # elsewhere a call needs no import, or we cannot read it
def funcs(path,src):
    code=X.languages.readable(path,src.encode())
    if path.endswith((".vue",".svelte")):   # the component is the whole file, its template included
        return {(s["parent"],s["name"]):(s,src if s["sig"].endswith("> component") else code[s["b0"]:s["b1"]].decode("utf8","replace")) for s in X.extract(path,src.encode())["syms"]}
    return {(s["parent"],s["name"]):(s,code[s["b0"]:s["b1"]].decode("utf8","replace")) for s in X.extract(path,src.encode())["syms"]}
def has_error(path,src):
    return X.parse(path,X.languages.readable(path,src.encode())).root_node.has_error
def check(repo,path,old,new,must_call=None,target=None,hide=(),copy_limit=.45,todo_id=None,why="",own_limit=30):
    """returns (ok, [messages]). must_call = 'path#name' of the locked function"""
    msg=[]; ok=True
    if has_error(path,new) and not has_error(path,old): return False,["the new file does not parse"]
    e=X.extract(path,new.encode()); o=funcs(path,old); n=funcs(path,new); changed=[k for k in n if k not in o or o[k][1]!=n[k][1]]
    gone=[k for k in o if k not in n]
    if not changed and gone and must_call and must_call.split("#")[1].split(".")[-1] in [i[2] for i in e["imports"]]+[i[1] for i in e["imports"]]:
        return True,[f"{', '.join(k[1] for k in gone)} removed, {must_call.split('#')[1]} imported instead"]   # the stub was replaced by an import
    if not changed: return False,["nothing changed in the file"]
    if re.search(r"TODO\("+(re.escape(todo_id) if todo_id else r"\w+")+r"\)",new): return False,["the TODO marker is still there"]
    if must_call:
        p,name=must_call.split("#"); name=name.split(".")[-1]
        ch=[n[k][0] for k in changed]; calls=[c for c in e["calls"] if any(s["b0"]<=c[2]<s["b1"] for s in ch)]
        local=[i[2] for i in e["imports"] if i[1]==name]+[name]; hit=[c for c in calls if re.split(r"\?\.|\.",c[0])[-1] in local]
        body=IMPORT.sub("","\n".join(n[k][1] for k in changed))   # importing it is not using it
        if not hit and re.search(r"\b("+"|".join(map(re.escape,local))+r")\b",body) and X.lang_of(path)!="go": hit=[(name,0,0)]   # passed as a value or used as JSX
        if not hit: ok=False; msg.append(f"locked function {name} is not called in the changed code")
        elif X.FAMILY[X.lang_of(path)] in FOLLOWS_IMPORTS and p!=path:
            im=[i for i in e["imports"] if i[1]==name or i[2]==name or (i[1]=="*" and any(c[0].startswith(i[2]+".") for c in hit))]
            if not im: ok=False; msg.append(f"{name} is called but not imported")
            else: msg.append(f"calls {name}, imported from {im[0][0]}")
        else: msg.append(f"calls {name}")
        added=sum(1 for l in difflib.unified_diff(old.splitlines(),new.splitlines(),n=0,lineterm="") if l[:1]=="+" and l[:3]!="+++" and l[1:].strip() and not re.match(r"\s*(//|#|\*|/\*)",l[1:]))
        if added>own_limit and len(why)<60: ok=False; msg.append(f"{added} new lines around one call to {name}: the lock covers a small part. Lock the function that does the main job, or submit with --why saying what was searched for the rest")
        if any(k[1]==name for k in changed if k not in o): ok=False; msg.append(f"a new local function is also called {name}: that is a re-write, not a reuse")
    lang=X.FAMILY[X.lang_of(path)]
    for k in changed:
        s,src=n[k]
        if s["end"]-s["line"]<4: continue
        for score,sym in client.call("near_copy",repo=repo,src=src,lang=lang,hide=[list(h) for h in hide]) or []:
            if score>=copy_limit and sym!=f"{path}#{k[1]}": ok=False; msg.append(f"{k[1]} is a near copy ({score:.0%}) of {sym}"); break
    return ok,msg
