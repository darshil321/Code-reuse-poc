import ast,sys,types
S='/home/claude/wt/sentry/src/sentry/utils/safe.py'
def fn(path,name):
    t=ast.parse(open(path).read()); n=[x for x in t.body if isinstance(x,ast.FunctionDef) and x.name==name]; return n
import typing,collections.abc
for a in 'ABC':
    import logging,json; ns=dict(vars(typing)); ns.update(logging=logging,json=json); ns.update(Mapping=collections.abc.Mapping,Sequence=collections.abc.Sequence,Callable=collections.abc.Callable)
    m=ast.Module([x for x in ast.parse(open(S).read()).body if isinstance(x,ast.Assign)][:0]+fn(S,'get_path')[-1:]+fn(f'/home/user/arms/{a}/se4/parsing.py','_infer_integration_id_from_card_action'),[])
    for n in m.body:
        n.decorator_list=[]; n.returns=None
        for g in n.args.args+n.args.kwonlyargs+n.args.posonlyargs+[x for x in(n.args.vararg,n.args.kwarg) if x]: g.annotation=None
    exec(compile(ast.fix_missing_locations(m),'x','exec'),ns); f=ns['_infer_integration_id_from_card_action']
    T=[({"value":{"payload":{"integrationId":12}}},12),({"value":{"payload":{}}},None),({"value":{}},None),({},None),({"value":None},None),({"value":{"payload":None}},None),({"value":"x"},None),({"value":{"payload":[1]}},None),({"value":{"payload":{"integrationId":"12"}}},12)]
    r=[]
    for d,w in T:
        try: g=f(d)
        except Exception as e: g=repr(e)
        r.append('ok' if g==w else f'{d}->{g}')
    print(a,r)
