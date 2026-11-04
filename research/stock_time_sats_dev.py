"""SATS vs time-of-day return persistence, exploratory development years only."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from research.stock_vol_dev import load_dev
from lab.odte import resample, atr, sats_flips
from lab.scalp import ScalpRules, simulate
from lab.options import realized_iv

def run(sym):
    df=load_dev(sym)
    b30=resample(df,30)
    clock=b30.index.hour*60+b30.index.minute
    r=b30.close / b30.open - 1
    # Only past same-clock returns; no part of today's 30-minute bar is used.
    history=r.groupby(clock).transform(lambda x:x.shift(1).rolling(5,min_periods=5).mean())
    b3=resample(df,3)
    a3=atr(b3); a3.index=a3.index+pd.Timedelta(minutes=3)
    valid=a3.index[(a3.index.hour*60+a3.index.minute>=585)&(a3.index.hour*60+a3.index.minute<=925)]
    groups={}
    for t in valid:
        groups.setdefault((t.normalize(),(t.hour*60+t.minute-570)//30),[]).append(t)
    hist_lookup=pd.Series(history.to_numpy(),index=b30.index)
    events=sats_flips(df,3)
    events=events[(events.time.dt.hour*60+events.time.dt.minute>=585)&(events.time.dt.hour*60+events.time.dt.minute<=925)].copy()
    times=pd.DatetimeIndex(events.time)
    buckets=times.normalize()+pd.to_timedelta(570+((times.hour*60+times.minute-570)//30)*30,unit="m")
    events["historical_sign"]=np.sign(hist_lookup.reindex(buckets).to_numpy())
    events["alignment"]=events.historical_sign*events.side
    iv=realized_iv(df.close)
    rows=[]
    for regime in ["all","agree","disagree"]:
        selected=events if regime=="all" else events[events.alignment>0] if regime=="agree" else events[events.alignment<0]
        for arm in ["signal","random0","random1","random2"]:
            if arm=="signal": signals=selected
            else:
                rng=np.random.default_rng(int(arm[-1])+9823)
                ctrl=[]
                for e in selected.itertuples():
                    pool=[t for t in groups.get((e.time.normalize(),(e.time.hour*60+e.time.minute-570)//30),[]) if t>=e.time]
                    if pool:
                        t=pool[rng.integers(len(pool))]
                        ctrl.append((t,e.side,a3.get(t,np.nan)))
                signals=pd.DataFrame(ctrl,columns=["time","side","atr"])
            rules=ScalpRules(tgt_atr=1.5,stop_atr=1,max_minutes=30,
                expiry="weekly" if sym in ("AMD","MU") else "0dte",
                half_spread_pct=0.015 if sym in ("AMD","MU") else None,
                strike_step=None if sym in ("AMD","MU") else 1.0)
            t=simulate(df,signals,sym,rules,iv)
            if t.empty: continue
            t["net_bps"]=np.where(t.side.eq("CALL"),1,-1)*(t.S1/t.S0-1)*10000-6
            for year,g in t.groupby(t.entry_time.dt.year):
                rows.append(dict(symbol=sym,filter=regime,arm=arm,year=year,
                   trades=len(g),net_bps=g.net_bps.mean(),option_usd=g.pnl_per_contract.mean()))
    return pd.DataFrame(rows)

if __name__=="__main__":
    sym=sys.argv[1]
    out=run(sym)
    out.to_csv(ROOT/"research"/f"stock_time_sats_dev_{sym}.csv",index=False)
    print(out.to_string(index=False),flush=True)
