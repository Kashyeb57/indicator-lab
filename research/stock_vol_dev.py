"""Development-only stock scalp exploration; no holdout inspection or trading."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from lab.odte import resample, atr, vwap, sats_flips, momentum_breakout
from lab.scalp import simulate, ScalpRules
from lab.options import realized_iv

def load_dev(sym):
    import gzip
    import io
    lines = []
    with gzip.open(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", "rt", encoding="utf-8") as source:
        lines.append(next(source))
        previous = ""
        for line in source:
            timestamp = line.split(",", 1)[0].strip('"')
            if timestamp < previous:
                raise ValueError("Input timestamps must be chronological")
            if timestamp[:4] >= "2024":
                break
            previous = timestamp
            lines.append(line)
    return pd.read_csv(io.StringIO("".join(lines)), index_col=0, parse_dates=True)

def run(sym):
    df = load_dev(sym)
    bars = resample(df, 3)
    # Ratio is known at signal close; long baseline is trailing and includes current bar.
    rv = np.log(bars.close).diff().rolling(20).std()
    ratio = rv / rv.rolling(130, min_periods=100).median()
    known = pd.Series(ratio.to_numpy(), index=bars.index + pd.Timedelta(minutes=3))
    # Use only full 30-minute windows during regular session.
    eligible = bars.index + pd.Timedelta(minutes=3)
    eligible = eligible[(eligible.hour * 60 + eligible.minute >= 585) &
                        (eligible.hour * 60 + eligible.minute <= 925)]
    groups = {}
    for t in eligible:
        groups.setdefault((t.normalize(), (t.hour * 60 + t.minute) // 30), []).append(t)
    iv = realized_iv(df.close)
    rows = []
    for name, events in [("sats", sats_flips(df, 3)),
                          ("breakout5_z2", momentum_breakout(df, 5, vol_z=2))]:
        events = events[(events.time.dt.hour * 60 + events.time.dt.minute >= 585) &
                        (events.time.dt.hour * 60 + events.time.dt.minute <= 925)].copy()
        # Most recent completed 3-minute volatility observation at signal close.
        events["ratio"] = known.reindex(pd.DatetimeIndex(events.time), method="ffill").to_numpy()
        for regime in ("all", "high", "low"):
            ev = events if regime == "all" else events[events.ratio >= 1.2] if regime == "high" else events[events.ratio <= 0.8]
            rng = np.random.default_rng(7741)
            control = []
            a3 = atr(bars)
            a3.index = a3.index + pd.Timedelta(minutes=3)
            for e in ev.itertuples():
                pool = [t for t in groups.get((e.time.normalize(), (e.time.hour * 60 + e.time.minute)//30), []) if t >= e.time]
                if pool:
                    t = pool[rng.integers(len(pool))]
                    control.append((t, e.side, a3.get(t, np.nan)))
            random_ev = pd.DataFrame(control, columns=["time", "side", "atr"])
            for arm, es in [("signal", ev), ("matched_random", random_ev)]:
                rules = ScalpRules(tgt_atr=1.5, stop_atr=1, max_minutes=30,
                    expiry="weekly" if sym in ("MU", "AMD") else "0dte",
                    half_spread_pct=0.015 if sym in ("MU", "AMD") else None,
                    strike_step=None if sym in ("MU", "AMD") else 1.0)
                t = simulate(df, es, sym, rules, iv)
                if t.empty: continue
                t["bps"] = np.where(t.side.eq("CALL"), 1, -1) * (t.S1/t.S0-1)*10000
                t["net_bps"] = t.bps - 6.0
                for year, g in t.groupby(t.entry_time.dt.year):
                    rows.append(dict(symbol=sym,strategy=name,regime=regime,arm=arm,year=year,
                                     trades=len(g),gross_bps=g.bps.mean(),net_bps=g.net_bps.mean(),
                                     win_pct=(g.net_bps>0).mean()*100,option_dollars=g.pnl_per_contract.mean()))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    sym = sys.argv[1]
    out = run(sym)
    out.to_csv(ROOT / "research" / f"stock_vol_dev_{sym}.csv", index=False)
    print(out.to_string(index=False), flush=True)
