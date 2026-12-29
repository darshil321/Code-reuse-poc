#!/usr/bin/env python3
"""MCP server (stdio) in front of server.py. Tools: find_existing, show_existing, check_file. Add to Claude Code with:
claude mcp add code-graph -- python3 /path/to/code/mcp_server.py"""
import sys,json,os,client,check,fleet
S={"type":"string"}; REPO=dict(S,description="indexed name of the project; leave it out for the project you are working in"); L={"type":"array","items":S}
TOOLS=[dict(name="find_existing",description="Search every function, class, hook and component that already exists, in this project and in every other indexed project. Call it BEFORE writing any new helper, hook, util or service. Give generic names and descriptions of the job itself, not this feature's own words. A good hit may be buried under a different name. The answer starts with how sure the match is; on a weak match, read the first five, and if none fits ask again in other words before writing new code.",inputSchema=dict(type="object",required=["need","names","phrases"],properties=dict(repo=REPO,need=S,file=dict(S,description="repo path of the file you are editing"),names=dict(L,description="4 to 6 names such a function might have"),phrases=dict(L,description="2 or 3 general descriptions of the job"),draft_code=dict(S,description="a short draft of the function (5 to 15 lines), matched against real code by its identifiers and its meaning. Always send one: it finds functions whose name you would never guess")))),
 dict(name="show_existing",description="Read the code of a result, by its path#name.",inputSchema=dict(type="object",required=["symbol"],properties=dict(repo=dict(S,description="the project in [brackets] for a result from another project; leave it out for the project you are working in"),symbol=S))),
 dict(name="check_file",description="Check an edited file: does it really call the function you committed to, and is any new function a near copy of an existing one.",inputSchema=dict(type="object",required=["path","old_code","new_code"],properties=dict(repo=REPO,path=S,old_code=S,new_code=S,must_call=dict(S,description="path#name"))))]
def here():
    name=fleet.project_at(os.getcwd())
    if not name: raise ValueError("this folder is not an indexed project: pass repo, or index it with graph.py add")
    return name
def run(n,a):
    a=dict(a,repo=a.get("repo") or here())
    if n=="find_existing": return client.find(a["repo"],todo=a["need"],file=a.get("file",""),names=a["names"],phrases=a["phrases"],draft=a.get("draft_code",""),k=10)
    if n=="show_existing":
        r=client.call("show",repo=a["repo"],symbol=a["symbol"]); return "\n\n".join(f"{x['path']}:{x['line']}\n{x['code']}" for x in r) if isinstance(r,list) and r else "not in the index: use the exact path#name"
    ok,m=check.check(a["repo"],a["path"],a["old_code"],a["new_code"],a.get("must_call")); return ("OK" if ok else "NOT OK")+"\n- "+"\n- ".join(m)
for line in sys.stdin:
    try: q=json.loads(line)
    except ValueError: continue
    if "id" not in q: continue
    m=q["method"]; r={"jsonrpc":"2.0","id":q["id"]}
    if m=="initialize": r["result"]=dict(protocolVersion=q["params"].get("protocolVersion","2025-06-18"),capabilities={"tools":{}},serverInfo=dict(name="code-graph",version="0.3"))
    elif m=="tools/list": r["result"]={"tools":TOOLS}
    elif m=="tools/call":
        try: r["result"]={"content":[{"type":"text","text":run(q["params"]["name"],q["params"].get("arguments",{}))}]}
        except Exception as e: r["result"]={"isError":True,"content":[{"type":"text","text":f"{type(e).__name__}: {e}"}]}
    elif m=="ping": r["result"]={}
    else: r["error"]={"code":-32601,"message":"unknown method"}
    print(json.dumps(r),flush=True)
