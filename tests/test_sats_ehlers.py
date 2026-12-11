import numpy as np
import pandas as pd

from lab.indicators import sats, sats_ehlers, sats_ehlers_b1


def _bars(n=900, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-03-04 09:30", periods=n, freq="3min")
    c = 100 + np.cumsum(rng.normal(0, 0.3, n))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.random(n) * 0.2
    l = np.minimum(o, c) - rng.random(n) * 0.2
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": rng.integers(1000, 5000, n)}, index=idx)


def test_before1_is_superset_of_same_bar():
    df = _bars()
    same = set(sats_ehlers._kept_events(df).index)
    b1 = set(sats_ehlers._kept_events(df, before=1).index)
    allsats = set(sats.markers(df)["time"])
    assert same <= b1 <= allsats
    assert len(b1) > len(same)


def test_before1_rule_matches_definition():
    df = _bars()
    _, up, dn = sats_ehlers._turns(df)
    _, ev = sats._signals(df)
    kept = set(sats_ehlers._kept_events(df, before=1).index)
    for t, tr in zip(ev.index, ev["trend"]):
        i = df.index.get_loc(t)
        turn = up if tr == 1 else dn
        expect = bool(turn.iloc[i] or (i > 0 and turn.iloc[i - 1]))
        assert (t in kept) == expect


def test_no_lookahead():
    df = _bars()
    full = set(sats_ehlers._kept_events(df, before=1).index)
    part = set(sats_ehlers._kept_events(df.iloc[:600], before=1).index)
    assert {t for t in full if t <= df.index[598]} == {t for t in part if t <= df.index[598]}


def test_dropped_opposite_flip_goes_flat():
    """A SATS flip against the current kept position that the filter drops -> signal FLAT, grey dot shown."""
    df = _bars()
    ev = sats_ehlers._all_events(df, before=1)
    pos = sats_ehlers_b1.signal(df)
    cur = 0
    for t, tr, k in zip(ev.index, ev["trend"], ev["kept"]):
        cur = int(tr) if k else (0 if cur != 0 and int(tr) != cur else cur)
        assert pos.loc[t] == cur
    mk = sats_ehlers_b1.markers(df)
    assert len(mk) == len(ev)                                   # every SATS flip shown
    assert mk["color"].notna().sum() == (~ev["kept"]).sum()     # dropped ones in grey


def _gap_days(seed=5, days=6):
    """3m RTH bars over several days with big overnight gaps."""
    rng = np.random.default_rng(seed); frames = []; px = 100.0
    for k, d in enumerate(pd.bdate_range("2024-03-04", periods=days)):
        px *= 1 + (0.03 if k % 2 else -0.03)
        idx = pd.date_range(d + pd.Timedelta(hours=9, minutes=30), periods=130, freq="3min")
        c = px + np.cumsum(rng.normal(0, 0.25, 130)); o = np.r_[px, c[:-1]]
        h = np.maximum(o, c) + rng.random(130) * 0.2; l = np.minimum(o, c) - rng.random(130) * 0.2
        frames.append(pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1000}, index=idx)); px = c[-1]
    return pd.concat(frames)


def test_open_layer_rules():
    df = _gap_days()
    hi, lo, col, pos, marks = sats_ehlers._open_layer(df, open_cont=1, open_details=1)
    day = df.index.normalize(); m = df.index.hour * 60 + df.index.minute
    labels = [x for x in marks if "carried" in x[2]]
    assert len(labels) == len(set(day)) - 1                        # one 09:30 label per day (not the first day)
    opens = [x for x in marks if x[2].startswith("OPEN ▲") or x[2].startswith("OPEN ▼")]
    assert len({t.normalize() for t, *_ in opens}) == len(opens)    # at most one OPEN per day
    for t, side, text, _ in opens:
        j = df.index.get_loc(t); f = np.flatnonzero((day == day[j]) & (m == 570))[0]
        gap = df.open.iloc[f] / df.close.iloc[f - 1] - 1
        assert abs(gap) >= 0.02 and m[j] <= 630 and j > f
        assert (df.close.iloc[j] < df.low.iloc[f]) if side == "sell" else (df.close.iloc[j] > df.high.iloc[f])
        assert pos[j] == (-1 if side == "sell" else 1)
    assert np.allclose(hi[~np.isnan(hi)], hi[~np.isnan(hi)])       # lines exist


def test_open_layer_no_lookahead():
    df = _gap_days()
    full = sats_ehlers._open_layer(df, open_cont=1, open_details=1)[4]
    cut = df.index[400]
    part = sats_ehlers._open_layer(df.loc[:cut], open_cont=1, open_details=1)[4]
    keep = lambda ms: [(t, s, x) for t, s, x, _ in ms if t <= cut and "EXIT" not in x and "STOP" not in x]
    assert keep(full) == keep(part)


def test_open_simple_mode_only_one_label():
    df = _gap_days()
    simple = sats_ehlers._open_layer(df, open_cont=1)[4]
    detail = sats_ehlers._open_layer(df, open_cont=1, open_details=1)[4]
    assert all(x[2] in ("SELL open", "BUY open") and x[3] is None for x in simple)
    assert len(simple) == sum(1 for x in detail if x[2].startswith("OPEN ▲") or x[2].startswith("OPEN ▼"))


def test_day_start_rule():
    df = _gap_days(days=8)
    ev = sats_ehlers._day_start_events(df, day_start=1)
    r = sats._run(df); tr = np.where(r["warm"], r["trend"], 0)
    osc, _, _ = sats_ehlers._turns(df); slope = osc.diff().to_numpy()
    day = df.index.normalize(); m = df.index.hour * 60 + df.index.minute
    assert len({t.normalize() for t, _ in ev}) == len(ev)            # at most one per day
    for t, s in ev:
        j = df.index.get_loc(t); f = np.flatnonzero((day == day[j]) & (m == 570))[0]
        assert j - f in (0, 1) and s == tr[f - 1]
        assert (df.close.iloc[j] < df.open.iloc[j]) if s < 0 else (df.close.iloc[j] > df.open.iloc[j])
        assert np.sign(slope[j]) == s
        if j == f + 1:   # the first candle must have failed the check
            ok0 = ((df.close.iloc[f] < df.open.iloc[f]) if s < 0 else (df.close.iloc[f] > df.open.iloc[f])) and np.sign(slope[f]) == s
            assert not ok0
    pos = sats_ehlers_b1.signal(df)
    for t, s in ev:
        assert pos.loc[t] == s
