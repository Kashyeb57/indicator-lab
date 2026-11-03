"""Print SATS signals on MU 3m (in US Central time, like Joyeb's TradingView) for parity checks."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas as pd
from live import feed
from lab.indicators import sats

sym = sys.argv[1] if len(sys.argv) > 1 else "MU"
df = feed.bars(sym, "3m")
m = sats.markers(df)
m["time_CT"] = (pd.to_datetime(m["time"]) - pd.Timedelta(hours=1)).dt.strftime("%a %H:%M")
print(f"{sym} 3m bars: {len(df)}  preset: {sats._run(df).preset.iloc[0]}")
print(m[["time_CT", "text"]].tail(22).to_string(index=False))
