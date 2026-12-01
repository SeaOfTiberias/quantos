import pickle, __main__, random, copy, statistics, sys
sys.path.insert(0, '.')
from scripts import measure_e4_book as eb, measure_e4_naked as mn
from scripts.measure_e4_book import max_drawdown
for k in ("CycleData","Cand","Side"): setattr(__main__,k,getattr(eb,k))
cycles,_=pickle.loads(eb.CACHE.read_bytes())
sig=mn.sigmas(cycles); acts=mn.load_actions()
rng=random.Random(20261201)
res={10:[],20:[]}
for i in range(500):
    cs=[]
    for cy in cycles:
        c2=copy.copy(cy); c2.cands=list(cy.cands); rng.shuffle(c2.cands); cs.append(c2)
    for mult in (10,20):
        b=mult*1e5
        bk=mn.run_naked(cs,sig,acts=acts,b=b)
        # run_naked mutates Leg objects only (new per run) -- cands untouched
        eq=[0.0]+[v for bc in bk for _,v in bc.equity]
        res[mult].append((sum(bc.pnl for bc in bk), max_drawdown(eq)/b, min(eq)/b, sum(len(bc.shortfall) for bc in bk)))
for mult,r in res.items():
    tot=sorted(x[0] for x in r); n=len(r)
    print(f"B Rs {mult}L: total p5 {tot[int(.05*n)]:,.0f} p50 {tot[n//2]:,.0f} p95 {tot[int(.95*n)]:,.0f}; "
          f"DD>25% {sum(x[1]>0.25 for x in r)/n:.1%}; wipe (cum < -40% B) {sum(x[2]< -0.40 for x in r)/n:.1%}; "
          f"any normal shortfall {sum(x[3]>0 for x in r)/n:.1%}; max DD median {statistics.median(x[1] for x in r):.1%}, p95 {sorted(x[1] for x in r)[int(.95*n)]:.1%}")
