import json,pickle,sys,glob,math
from search import rrf
G={g["id"]:g for g in json.load(open("gold.json"))}
EV={}; R={}
for f in glob.glob("ev_*.pkl"):
    d=pickle.load(open(f,"rb"))
    for k,v in d["out"].items(): EV[k]=v; R[k]=d["rows"]
PH=[f"phrase_words{j}" for j in range(3)]; PM=[f"phrase_meaning{j}" for j in range(3)]
def order(s): return sorted(s,key=lambda i:-s[i])
def fuse(L,ks,w=None,k=20): return rrf([L[x] for x in ks if L.get(x)],k,[w[i] for i,x in enumerate(ks) if L.get(x)] if w else None)
def signals(s,rows,a=.25,top=300):
    o={}
    for i in order(s)[:top]:
        r=rows[i]; b=1+a*(math.log1p(r["users"])/3)+.15*r["exported"]+.05*r["has_test"]+.05*bool(r["doc"])
        if not r["exported"]: b*=.7
        if r["users"]==0: b*=.75
        o[i]=s[i]*b
    return o
def runs(id):
    L,rows=EV[id]["L"],R[id]; O={}
    O["plain search: raw code, words"]=L["plain_words"]; O["plain search: raw code, meaning"]=L["plain_meaning"]
    O["index: words"]=L["words"]; O["index: meaning"]=L["meaning"]
    b=fuse(L,["words","meaning"]); O["index: words+meaning"]=order(b)
    O["index: words+meaning, users/tests"]=order(signals(b,rows))
    e=fuse(L,["words","meaning","names"]+PH+PM,[1,1,1.5]+[.5]*6); O["+ guessed names and phrases"]=order(e)
    x=fuse(L,["words","meaning","names","exact_name"]+PH+PM,[1,1,1.5,2]+[.5]*6); O["+ exact name hits"]=order(x)
    y=fuse(L,["words","meaning","names","exact_name","code"]+PH+PM,[1,1,1.5,2,1]+[.5]*6); O["+ draft code match"]=order(y)
    O["all + users/tests"]=order(signals(y,rows)); O["all but code + users/tests"]=order(signals(x,rows))
    B={k[6:]:v for k,v in L.items() if k.startswith("blind_")}
    e=fuse(B,["words","meaning","names"]+PH+PM,[1,1,1.5]+[.5]*6); O["BLIND + names and phrases"]=order(e)
    x=fuse(B,["words","meaning","names","exact_name"]+PH+PM,[1,1,1.5,2]+[.5]*6); O["BLIND + exact name hits"]=order(x)
    y=fuse(B,["words","meaning","names","exact_name","code"]+PH+PM,[1,1,1.5,2,1]+[.5]*6); O["BLIND + draft code"]=order(y)
    O["BLIND all + users/tests"]=order(signals(y,rows))
    O["graph vote only"]=B.get("graph_vote",[])
    NEAR=EV[id]["near"]
    v=fuse(B,["words","meaning","names","exact_name","code","graph_vote"]+PH+PM,[1,1,1.5,2,1,1]+[.5]*6); O["BLIND + graph vote"]=order(v)
    y2={i:y[i]*(1+.5*NEAR.get(i,0)) for i in y}; O["BLIND + nearness"]=order(y2)
    O["BLIND all + nearness + users/tests"]=order(signals(y2,rows)); O["BLIND all + near + users + graph"]=order(signals({i:v[i]*(1+.5*NEAR.get(i,0)) for i in v},rows))
    O["FINAL blind"]=final(L,rows,NEAR); O["FINAL first guesses"]=final(L,rows,NEAR,pre="")
    for d in ("words","meaning","names","exact_name","code","phrase"): O["FINAL blind without "+d]=final(L,rows,NEAR,drop=(d,))
    O["FINAL blind without users/tests"]=final(L,rows,NEAR,users=False); O["FINAL blind without nearness"]=final(L,rows,NEAR,nearness=False)
    O["real hand-written code only"]=L["real_code"]
    return O
CFG=dict(words=.5,meaning=.5,names=3,exact_name=2,code=2,phrase=.5,near=.5,users=.25)  # fixed on the 12 practice cases before the 38 test cases were scored
def final(L,rows,near,pre="blind_",users=True,nearness=True,drop=()):
    B={k[len(pre):]:v for k,v in L.items() if k.startswith(pre)} if pre else L
    ks=[k for k in ["words","meaning","names","exact_name","code"] if k not in drop]; ph=[] if "phrase" in drop else PH+PM
    y=fuse(B,ks+ph,[CFG[k] for k in ks]+[CFG["phrase"]]*len(ph))
    if nearness: y={i:y[i]*(1+CFG["near"]*near.get(i,0)) for i in y}
    return order(signals(y,rows,CFG["users"]) if users else y)
def rank(o,A):
    for n,i in enumerate(o,1):
        if i in A: return n
    return 9999
if __name__=="__main__":
    sp=sys.argv[1]; ids=[i for i in EV if G[i]["split"]==sp]; T={}
    for i in ids:
        for k,o in runs(i).items(): T.setdefault(k,{})[i]=rank(o,set(EV[i]["A"]))
    print(sp,len(ids),"stored:",sum(bool(EV[i]["A"]) for i in ids))
    print(f"{'':38s} top1 top5 top10 top50 top200")
    for k,v in T.items(): print(f"{k:38s} "+" ".join(f"{sum(x<=n for x in v.values()):4d}" for n in(1,5,10,50,200)))
    if len(sys.argv)>2:
        for i in ids: print(i,G[i]["answers"][0]["name"],{k[-14:]:v[i] for k,v in T.items()})
    json.dump(T,open(f"ranks_{sp}.json","w"))
