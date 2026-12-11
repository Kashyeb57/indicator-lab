"""Freeze dev-year selections and score random/model-option comparators."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pandas as pd
import numpy as np
from research.sats_input_grid import configs,events,load_dev,resample,stock_path,annual
from lab.indicators import sats
from lab.odte import random_entries
from lab.scalp import simulate,ScalpRules
from lab.options import realized_iv

SYMS=["SPY","QQQ","IWM","MU","AMD"]
def select():
    data=pd.concat([pd.read_csv(ROOT/"research"/f"sats_input_grid_{s}.csv") for s in SYMS])
    picked={}
    for y in [2020,2021,2022,2023]:
        train=data[data.year<y]
        by=train.groupby(["config","symbol"]).apply(lambda g: pd.Series(
             {"n":g.trades.sum(),"net":np.average(g.net_bps,weights=g.trades)}),include_groups=False)
        eligible=by.groupby("config").filter(lambda g:len(g)==5 and (g.n>=50).all())
        rank=eligible.groupby("config").net.mean().sort_values(ascending=False)
        picked[str(y)]=str(rank.index[0])
    (ROOT/"research"/"sats_input_walkforward_selection.json").write_text(json.dumps(picked,indent=2))
    out=[]
    for y,key in picked.items():
        for arm,cfg in [("selected",key),("original","c00_confirm1_score0")]:
            g=data[(data.year==int(y))&(data.config==cfg)].copy()
            g["arm"]=arm;out.append(g)
    out=pd.concat(out);out.to_csv(ROOT/"research"/"sats_input_walkforward.csv",index=False)
    print(json.dumps(picked),flush=True)
    print(out.groupby("arm").apply(lambda g: np.average(g.net_bps,weights=g.trades),include_groups=False),flush=True)

def compare(sym):
    chosen=json.loads((ROOT/"research"/"sats_input_walkforward_selection.json").read_text())
    df=load_dev(sym);bars=resample(df,3);iv=realized_iv(df.close)
    cs=list(configs());out=[]
    cache={}
    for key in set(chosen.values())|{"c00_confirm1_score0"}:
        core,k,score=key.split("_")
        r=sats._run(bars,**cs[int(core[1:])])
        cache[key]=events(bars,r,int(k.replace("confirm","")),int(score.replace("score","")))
    for y,key in chosen.items():
        for arm,ev in [("selected",cache[key]),("original",cache["c00_confirm1_score0"])]+[
           (f"random_3m_{seed}",random_entries(df,3,per_day=4,seed=seed)) for seed in [0,1,2]]:
            ev=ev[ev.time.dt.year==int(y)]
            rules=ScalpRules(tgt_atr=1.5,stop_atr=1,max_minutes=30,first_entry="09:45",last_entry="15:25",
                expiry="weekly" if sym in ["MU","AMD"] else "0dte",
                half_spread_pct=0.015 if sym in ["MU","AMD"] else None,
                strike_step=None if sym in ["MU","AMD"] else 1.0)
            t=simulate(df,ev,sym,rules,iv)
            if len(t):
                net=np.where(t.side.eq("CALL"),1,-1)*(t.S1/t.S0-1)*10000-6
                out.append(dict(symbol=sym,year=int(y),arm=arm,config=key if arm=="selected" else "",
                    trades=len(t),net_bps=net.mean(),option_dollars=t.pnl_per_contract.mean(),
                    weak_pct=100*(net<=0).mean()))
    pd.DataFrame(out).to_csv(ROOT/"research"/f"sats_input_comparison_{sym}.csv",index=False)
    print(f"DONE comparator {sym}",flush=True)

if __name__=="__main__":
    if sys.argv[1]=="select":select()
    else:compare(sys.argv[1])
