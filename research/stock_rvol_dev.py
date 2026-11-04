"""Explore same-clock relative volume on dev years only; no broker access."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from research.stock_vol_dev import load_dev
from lab.odte import resample, atr, sats_flips, momentum_breakout
from lab.scalp import ScalpRules, simulate
from lab.options import realized_iv

def run(sym):
    df=load_dev(sym)
    b5=resample(df,5)
    clock=b5.index.hour*60+b5.index.minute
    # Each bar's volume is compared only with the same bar of the previous 20 sessions.
    baseline=b5.volume.groupby(clock).transform(lambda x:x.shift(1).rolling(20,min_periods=15).mean())
    ratio=b5.volume / baseline
    known=pd.Series(ratio.to_numpy(),index=b5.index+pd.Timedelta(minutes=5))
    b3=resample(df,3)
    a3=atr(b3); a3.index=a3.index+pd.Timedelta(minutes=3)
    valid=a3.index[(a3.index.hour*60+a3.index.minute>=585)&(a3.index.hour*60+a3.index.minute<=925)]
    groups={}
    for t in valid:
        groups.setdefault((t.normalize(),(t.hour*60+t.minute)//30),[]).append(t)
    iv=realized_iv(df.close)
    rows=[]
    for name,events in [("sats",sats_flips(df,3)),("breakout5_z2",momentum_breakout(df,5,vol_z=2))]:
        ev=events[(events.time.dt.hour*60+events.time.dt.minute>=585)&(events.time.dt.hour*60+events.time.dt.minute<=925)].copy()
        ev["rvol"]=known.reindex(pd.DatetimeIndex(ev.time),method="ffill").to_numpy()
        for regime in ["all","rvol_above_1_5"]:
            selected=ev if regime=="all" else ev[ev.rvol>=1.5]
            rng=np.random.default_rng(7741)
            ctrl=[]
            for e in selected.itertuples():
                pool=[t for t in groups.get((e.time.normalize(),(e.time.hour*60+e.time.minute)//30),[]) if t>=e.time]
                if pool:
                    t=pool[rng.integers(len(pool))]
                    ctrl.append((t,e.side,a3.get(t,np.nan)))
            random=pd.DataFrame(ctrl,columns=["time","side","atr"])
            for arm,signals in [("signal",selected),("matched_random",random)]:
                rules=ScalpRules(tgt_atr=1.5,stop_atr=1,max_minutes=30,
                    expiry="weekly" if sym in ("AMD","MU") else "0dte",
                    half_spread_pct=0.015 if sym in ("AMD","MU") else None,
                    strike_step=None if sym in ("AMD","MU") else 1.0)
                t=simulate(df,signals,sym,rules,iv)
                if t.empty: continue
                t["net_bps"]=np.where(t.side.eq("CALL"),1,-1)*(t.S1/t.S0-1)*10000-6
                for year,g in t.groupby(t.entry_time.dt.year):
                    rows.append(dict(symbol=sym,strategy=name,filter=regime,arm=arm,year=year,
                       trades=len(g),net_bps=g.net_bps.mean(),option_usd=g.pnl_per_contract.mean()))
    return pd.DataFrame(rows)

if __name__=="__main__":
    sym=sys.argv[1]
    out=run(sym)
    out.to_csv(ROOT/"research"/f"stock_rvol_dev_{sym}.csv",index=False)
    print(out.to_string(index=False),flush=True)
