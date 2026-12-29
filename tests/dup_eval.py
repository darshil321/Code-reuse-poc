"""How often does the near-copy guard catch a real hand-written duplicate, and how often does it stop an ordinary function?"""
import sys,json,random,sqlite3; sys.path.insert(0,'/home/user/tools'); import client
from concurrent.futures import ThreadPoolExecutor as T
G=json.load(open('/home/user/.held/gold.json')); L={'sentry':'python','kubernetes':'go','grafana':'typescript','kibana':'typescript'}
def one(c):
    if c['repo'] not in L: return
    r=client.call('near_copy',repo=c['repo'],src=c['F_src'],lang=L[c['repo']],hide=[[c['F_file'],c['F']]])
    return c['id'],r,[a['name'] for a in c['answers']],len(c['F_src'].splitlines())
rs=[x for x in T(6).map(one,G) if x]; bad=[x for x in rs if not isinstance(x[1],list)]; print('cases',len(rs),'errors',bad[:1])
for t in(.3,.45,.6):
    print(t,'any match',sum(any(s>=t for s,_ in r[1]) for r in rs),'match is the real answer',sum(any(s>=t and y.split('#')[-1] in r[2] for s,y in r[1]) for r in rs))
print([(r[0],r[1][0]) for r in rs if r[1] and r[1][0][0]>=.45])
random.seed(4); O=[]
for repo in L:
    rows=sqlite3.connect(f'dbs/{repo}.db').execute("select path,name from symbol where kind in('function','method') and end_line-line between 5 and 60 and in_test_dir=0 and is_test_case=0").fetchall()
    O+=[(repo,p,n) for p,n in random.sample(rows,60)]
def two(x):
    repo,p,n=x; s=client.call('show',repo=repo,symbol=f'{p}#{n}')
    if not isinstance(s,list) or not s: return
    r=client.call('near_copy',repo=repo,src=s[0]['code'],lang=L[repo],hide=[[p,n]]); return repo,(r[0][0] if isinstance(r,list) and r else 0),f'{p}#{n}',r[0][1] if isinstance(r,list) and r else ''
o=[x for x in T(6).map(two,O) if x]; print('ordinary functions',len(o))
for t in(.3,.45,.6): print(t,'flagged',sum(x[1]>=t for x in o),{r:sum(x[1]>=t for x in o if x[0]==r) for r in L})
for x in [x for x in o if x[1]>=.45][:12]: print(' ',x)
json.dump({'cases':rs,'ordinary':o},open('/home/user/.held/dup_eval.json','w'))
