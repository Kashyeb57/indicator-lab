"""Finite SATS development grid, causal walk-forward selection. Never reads holdout OHLCV."""
import sys,itertools,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from lab.indicators import sats
from lab.odte import resample,atr
from research.stock_vol_dev import load_dev

def configs():
    for a,b,eff,cf in itertools.product([10,21],[1.5,2.25,3.0],[True,False],[True,False]):
        yield dict(preset="Custom",tf_minutes=3,atr_len=a,base_mult=b,er_len=14,
                   rsi_len=9,sl_mult=1,use_eff_atr=eff,use_char_flip=cf)

def events(bars,r,k,score):
    tr=r.trend.to_numpy()
    starts=np.flatnonzero(np.r_[False,tr[1:]!=tr[:-1]] & r.warm.to_numpy())
    positions=[]
    for i in starts:
        j=i+k-1
        if j<len(tr) and (tr[i:j+1]==tr[i]).all() and (score==0 or r.score.iloc[i]>=score):
            # Confirmation is dated at its own close, never backdated.
            if bars.index[j].normalize()==bars.index[i].normalize(): positions.append(j)
    a=atr(bars)
    return pd.DataFrame(dict(time=bars.index[positions]+pd.Timedelta(minutes=3),
                              side=tr[positions],atr=a.iloc[positions].to_numpy()))

def stock_path(df,ev):
    idx=df.index; o=df.open.to_numpy();h=df.high.to_numpy();l=df.low.to_numpy();c=df.close.to_numpy()
    day=idx.normalize();tod=idx.hour*60+idx.minute
    loc=pd.Series(np.arange(len(idx)),index=idx)
    result=[];busy=-1
    for e in ev.sort_values("time").itertuples():
        i=loc.get(e.time)
        if i is None or i<=busy or not 585<=tod[i]<=925 or not e.atr>0: continue
        side=e.side;entry=o[i];stop=entry-side*e.atr;target=entry+side*1.5*e.atr
        last=i;reason="time"
        for j in range(i,min(i+30,len(idx))):
            if day[j]!=day[i]:break
            last=j
            if (l[j]<=stop if side>0 else h[j]>=stop):
                px=(o[j] if j>i and (o[j]<stop if side>0 else o[j]>stop) else stop);reason="stop";break
            if (h[j]>=target if side>0 else l[j]<=target):
                px=(o[j] if j>i and (o[j]>target if side>0 else o[j]<target) else target);reason="target";break
            px=c[j]
        gross=side*(px/entry-1)*10000
        result.append((idx[i].year,gross-6,gross,reason=="stop"))
        busy=last
    return pd.DataFrame(result,columns=["year","net_bps","gross_bps","stop"])

def annual(t,**meta):
    rows=[]
    for y,g in t.groupby("year"):
        rows.append(dict(**meta,year=int(y),trades=len(g),net_bps=g.net_bps.mean(),
            gross_bps=g.gross_bps.mean(),weak_pct=100*g.net_bps.le(0).mean(),stop_pct=100*g.stop.mean()))
    return rows

def run(sym):
    df=load_dev(sym);bars=resample(df,3);rows=[]
    cs=list(configs())
    if sym=="SPY":
        (ROOT/"research"/"sats_input_grid.json").write_text(json.dumps(
            {"core":cs,"confirm_bars":[1,2],"min_score":[0,40],"stock_roundtrip_bps":6,
             "exit":"1ATR stop/1.5ATR target/30min","years":"2019-2023"},indent=2))
    for n,p in enumerate(cs):
        r=sats._run(bars,**p)
        for k,score in itertools.product([1,2],[0,40]):
            key=f"c{n:02d}_confirm{k}_score{score}"
            ev=events(bars,r,k,score)
            rows.extend(annual(stock_path(df,ev),symbol=sym,config=key))
        print(f"{sym}: core {n+1}/{len(cs)}",flush=True)
    out=pd.DataFrame(rows)
    out.to_csv(ROOT/"research"/f"sats_input_grid_{sym}.csv",index=False)
    print(f"DONE {sym}",flush=True)

if __name__=="__main__":run(sys.argv[1])
