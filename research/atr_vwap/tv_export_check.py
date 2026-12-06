import csv,sys,statistics as st,collections as C,datetime as dt
def load(p):
    rows=list(csv.DictReader(open(p,encoding='utf-8-sig')))
    T={}
    for r in rows:
        n=int(r['Trade number']);T.setdefault(n,{})
        pk=[k for k in r if k.startswith('Price')][0]; pn=[k for k in r if k.startswith('Net PnL')][0]
        if r['Type'].startswith('Entry'):
            T[n].update(side='L' if 'long' in r['Type'] else 'S',et=r['Date and time'],ep=float(r[pk]),units=float(r['Size (value)'])/float(r[pk]))
        else:
            T[n].update(xt=r['Date and time'],xp=float(r[pk]),sig=r['Signal'],pnl=float(r[pn]))
    out=[]
    for n,t in sorted(T.items()):
        pts=(t['xp']-t['ep'])*(1 if t['side']=='L' else -1)
        t['pts']=pts;t['n']=n;out.append(t)
    return out
for name,p,lot_now in [('NIFTY','nifty.csv',65),('BANKNIFTY','bn.csv',30)]:
    tr=load(sys.argv[1]+'/'+p)
    print('=====',name,len(tr),'trades',tr[0]['et'],'->',tr[-1]['xt'],' units/trade (median):',st.median(t['units'] for t in tr))
    on=[t for t in tr if t['et'][:10]!=t['xt'][:10]]
    print('overnight holds:',len(on), [ (t['et'],t['xt']) for t in on][:12])
    late=[t for t in tr if t['xt'][11:]>'15:15']; print('exits after 15:15:',[(t['et'],t['xt']) for t in late])
    ents=C.Counter(t['et'][11:] for t in tr); print('entry times:',sorted(ents.items()))
    pts=[t['pts'] for t in tr]
    lv=[t['ep'] for t in tr]
    print('gross pts/trade mean %.2f median %.2f; as %% of price: %.4f%%'%(st.mean(pts),st.median(pts),100*st.mean(p/l for p,l in zip(pts,lv))))
    for cost_bps in (0,2,3,5):
        net=[p-l*cost_bps/1e4 for p,l in zip(pts,lv)]
        m=C.defaultdict(list)
        for t,x in zip(tr,net): m[t['et'][:7]].append(x/t['ep']*1e4)
        mm=[st.mean(v) for v in m.values()]
        tt=st.mean(mm)/(st.stdev(mm)/len(mm)**.5)
        print(' cost %d bps r/t: mean net %.2f bps/trade, monthly t %.2f, PF %.2f'%(cost_bps,st.mean(x/l*1e4 for x,l in zip(net,lv)),tt,sum(x for x in net if x>0)/-sum(x for x in net if x<0)))
    for k in ('sig','side'):
        g=C.defaultdict(list)
        for t in tr: g[t[k]].append(t['pts']/t['ep']*1e4)
        print(k,{a:(len(b),round(st.mean(b),1)) for a,b in g.items()})
    y=C.defaultdict(list)
    for t in tr: y[t['et'][:4]].append(t['pts']/t['ep']*1e4)
    print('by year bps gross:',{a:(len(b),round(st.mean(b),1),round(sum(b))) for a,b in sorted(y.items())})
    ex=C.defaultdict(list)
    for t in tr: ex[t['sig']].append(t['pts']>0)
    print('win rate by exit:',{a:round(sum(b)/len(b),3) for a,b in ex.items()})
print('=== extra')
tr=load(sys.argv[1]+'/nifty.csv')
on=[t for t in tr if t['et'][:10]!=t['xt'][:10]]
print('NIFTY overnight n',len(on),'sum pts',round(sum(t['pts'] for t in on),1),'of total',round(sum(t['pts'] for t in tr),1))
for name,p in [('NIFTY','nifty.csv'),('BN','bn.csv')]:
    tr=load(sys.argv[1]+'/'+p)
    # TV 30m-chart convention check: entries at 09:15 bar
    e=[t for t in tr if t['et'][11:]=='09:15']
    print(name,'entries stamped 09:15:',len(e))
