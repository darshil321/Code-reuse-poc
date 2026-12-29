"""A tsconfig made from the inventory: every workspace package name -> its source folder, so SCIP can link across packages without npm install.
scip_tsconfig.py REPO writes tsconfig.scip.json into that repo (delete it afterwards)."""
import sqlite3,json,sys,conf
repo=sys.argv[1]; r=conf.root(repo); c=sqlite3.connect(conf.db(repo)); paths={}; inc=[]
for n,root in c.execute("select name,root from component where kind='npm' and root!=''"):
    inc.append(root+"/src"); j=json.load(open(f"{r}/{root}/package.json")); m=j.get("main") if str(j.get("main","")).startswith("src") else "src/index.ts"
    paths[n]=[f"./{root}/{m}"]; 
    for k,v in (j.get("exports") or {}).items():
        if k not in(".","./package.json") and isinstance(v,str): paths[n+k[1:]]=[f"./{root}/{v.lstrip('./')}"]
    paths.setdefault(n+"/*",[f"./{root}/src/*"])
json.dump({"include":inc,"exclude":["**/*.stories.tsx","**/node_modules"],"compilerOptions":{"target":"es2022","module":"esnext","moduleResolution":"bundler","jsx":"react-jsx","allowJs":False,"skipLibCheck":True,"noEmit":True,"baseUrl":".","paths":paths,"types":[],"resolveJsonModule":True,"strict":False}},open(f"{r}/tsconfig.scip.json","w"))
print(len(paths))
