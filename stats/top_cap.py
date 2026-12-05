"""미국 시가총액 1위 교체: 새 1위와 밀려난 기존 1위의 주가 추이.

데이터 (사용자 지정: 공개 자료로 1990년대부터)
- 시가총액: companiesmarketcap.com 의 회사별 시가총액 기록 (1996-01 ~, 처음엔 월말, 최근은 주 단위).
- 일별 시가총액 = 그날 종가 × (기록일의 시가총액 ÷ 기록일 종가)를 기록일 사이에서 로그 선형 보간한 값.
  기록일에는 공개 값과 같고, 그 사이 날은 주식 수(자사주 매입·증자)가 고르게 변했다고 보고 메운다.
- 주가: 야후 파이낸스 종가 (분할만 반영, 배당 미포함 = 주가 수익률). 비교 지수는 S&P 500(^GSPC, 가격 지수).

1위 교체 (사용자 지정): 새 회사가 1위에 오른 뒤 20거래일 연속 1위를 지키면 교체로 본다.
기준일은 처음 1위에 오른 날(그날 종가). 20일을 못 채운 잠깐의 역전은 무시한다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# 야후 티커: (이름, companiesmarketcap 주소 이름). 1996년 이후 1위 후보가 될 만한 대형주.
COMPANIES = {
    "GE": ("GE", "general-electric"), "MSFT": ("마이크로소프트", "microsoft"), "XOM": ("엑손모빌", "exxon-mobil"),
    "CSCO": ("시스코", "cisco"), "INTC": ("인텔", "intel"), "WMT": ("월마트", "walmart"), "KO": ("코카콜라", "coca-cola"),
    "MRK": ("머크", "merck"), "PFE": ("화이자", "pfizer"), "IBM": ("IBM", "ibm"), "C": ("씨티그룹", "citigroup"),
    "BRK-B": ("버크셔 해서웨이", "berkshire-hathaway"), "AAPL": ("애플", "apple"), "GOOGL": ("알파벳", "alphabet-google"),
    "AMZN": ("아마존", "amazon"), "META": ("메타", "meta-platforms"), "NVDA": ("엔비디아", "nvidia"),
    "AVGO": ("브로드컴", "broadcom"), "TSLA": ("테슬라", "tesla"),
}
INDEX = "^GSPC"
CONFIRM_DAYS = 20
# (키, 개월, 이름, 기준일): date = 처음 1위에 오른 날, confirm = 20거래일째(교체가 확정돼 알 수 있는 날)
WINDOWS = [("pre3m", -3, "교체 전 3개월", "date"), ("post1m", 1, "교체 후 1개월", "date"), ("post3m", 3, "교체 후 3개월", "date"),
           ("post6m", 6, "교체 후 6개월", "date"), ("post12m", 12, "교체 후 1년", "date"),
           ("conf3m", 3, "확정 후 3개월", "confirm"), ("conf12m", 12, "확정 후 1년", "confirm")]
PATH_PRE, PATH_POST = 63, 252


def _r(v, n=2):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)


def daily_caps(closes: dict[str, pd.Series], mcaps: dict[str, pd.Series]) -> pd.DataFrame:
    """날짜 × 티커 일별 시가총액(달러). 기록이 시작되기 전 날짜는 비워 둔다."""
    out = {}
    for t, close in closes.items():
        mc = mcaps[t]
        close = close[close.index >= mc.index[0] - pd.Timedelta(days=7)]
        # 기록일(휴장이면 그 전 거래일) 종가로 배수 계산
        idx = close.index.searchsorted(mc.index, side="right") - 1
        ok = idx >= 0
        f = pd.Series(np.log(mc.values[ok] / close.values[idx[ok]]), index=close.index[idx[ok]])
        f = f[~f.index.duplicated(keep="last")]
        lf = f.reindex(close.index).interpolate(method="index", limit_area="inside")
        lf = lf.ffill()  # 마지막 기록일 뒤 며칠은 마지막 배수 유지
        cap = close * np.exp(lf)
        out[t] = cap[cap.index >= f.index[0]]
    return pd.DataFrame(out).sort_index()


def find_changes(caps: pd.DataFrame) -> tuple[list[dict], pd.Series]:
    """20거래일 연속 유지로 확정된 1위 교체 목록과 일별 1위 티커."""
    caps = caps[caps.notna().sum(axis=1) >= 2]
    leader = caps.idxmax(axis=1)
    runs, start = [], 0
    vals = leader.values
    for i in range(1, len(vals) + 1):
        if i == len(vals) or vals[i] != vals[start]:
            runs.append((vals[start], start, i - start))
            start = i
    events, confirmed = [], runs[0][0]
    for k, (t, s, n) in enumerate(runs):
        if t == confirmed or n < CONFIRM_DAYS:
            continue
        d = leader.index[s]
        row = caps.loc[d].dropna().sort_values(ascending=False)
        events.append({"date": d, "confirm": leader.index[s + CONFIRM_DAYS - 1], "new": t, "old": confirmed, "old_rank": int(list(row.index).index(confirmed) + 1),
                       "new_cap": float(row[t]), "old_cap": float(row[confirmed])})
        confirmed = t
    return events, leader


def confirmed_leader(caps: pd.DataFrame) -> pd.Series:
    """날짜 → 그날 장 마감 기준으로 '확정된' 1위 티커. 새 1위는 20거래일째(확정일)부터 1위로 친다.
    그날까지 알 수 있는 정보만 쓰므로 그날 신호에 써도 미래 정보가 섞이지 않는다."""
    events, leader = find_changes(caps)
    out = pd.Series(events[0]["old"] if events else leader.iloc[0], index=leader.index, dtype=object)
    for e in events:
        out[out.index >= e["confirm"]] = e["new"]
    return out


def _close_on_or_before(s: pd.Series, d: pd.Timestamp):
    i = s.index.searchsorted(d, side="right") - 1
    return float(s.iloc[i]) if i >= 0 else None


def _window_ret(s: pd.Series, d0: pd.Timestamp, months: int, last: pd.Timestamp):
    b = _close_on_or_before(s, d0)
    td = d0 + pd.DateOffset(months=months)
    if td > last or b is None:
        return None
    v = _close_on_or_before(s, td)
    if v is None:
        return None
    return (b / v - 1) if months < 0 else (v / b - 1)


def _summ(x: pd.Series) -> dict:
    x = x.dropna()
    return {"n": int(len(x)), "mean_pct": _r(x.mean() * 100) if len(x) else None,
            "median_pct": _r(x.median() * 100) if len(x) else None,
            "win_pct": _r((x > 0).mean() * 100, 1) if len(x) else None,
            "best_pct": _r(x.max() * 100) if len(x) else None, "worst_pct": _r(x.min() * 100) if len(x) else None}


def analyze(closes: dict[str, pd.Series], mcaps: dict[str, pd.Series], spx: pd.Series) -> dict[str, list[dict]]:
    caps = daily_caps(closes, mcaps)
    events, leader = find_changes(caps)
    last = min(spx.index[-1], caps.index[-1])
    name = lambda t: COMPANIES[t][0]

    ev_rows, ret_rows, path_rows = [], [], []
    for i, e in enumerate(events):
        d = e["date"]
        nxt = events[i + 1]["date"] if i + 1 < len(events) else None
        held = int(((leader.index >= d) & ((leader.index < nxt) if nxt is not None else True)).sum())
        row = {"no": i + 1, "date": d.strftime("%Y-%m-%d"), "confirm_date": e["confirm"].strftime("%Y-%m-%d"), "new": name(e["new"]), "new_ticker": e["new"],
               "old": name(e["old"]), "old_ticker": e["old"], "old_rank": e["old_rank"],
               "new_cap_b": _r(e["new_cap"] / 1e9, 1), "old_cap_b": _r(e["old_cap"] / 1e9, 1),
               "reign_days": held, "reign_ongoing": nxt is None,
               "next_change": nxt.strftime("%Y-%m-%d") if nxt is not None else None}
        for key, mo, _, base in WINDOWS:
            d0 = e[base]
            s_ret = _window_ret(spx, d0, mo, last)
            row[f"spx_{key}_pct"] = _r(s_ret * 100) if s_ret is not None else None
            for role, t in (("new", e["new"]), ("old", e["old"])):
                r = _window_ret(closes[t], d0, mo, last)
                row[f"{role}_{key}_pct"] = _r(r * 100) if r is not None else None
                row[f"{role}_{key}_ex_pp"] = _r((r - s_ret) * 100) if r is not None and s_ret is not None else None
        ev_rows.append(row)
        # 추이: 기준일 = 100, 거래일 -63 ~ +252
        si = spx.index.get_indexer([d], method="ffill")[0]
        for role, t in (("새 1위", e["new"]), ("밀려난 1위", e["old"])):
            c = closes[t]
            i0 = c.index.get_indexer([d], method="ffill")[0]
            for off in range(-PATH_PRE, PATH_POST + 1):
                j, k = i0 + off, si + off
                if 0 <= j < len(c) and 0 <= k < len(spx):
                    lv = c.iloc[j] / c.iloc[i0] * 100
                    sp = spx.iloc[k] / spx.iloc[si] * 100
                    path_rows.append({"no": i + 1, "role": role, "offset": off, "level": lv, "rel": lv / sp * 100})

    # 요약: 역할 × 기간
    for role, label in (("new", "새 1위"), ("old", "밀려난 1위")):
        for key, _, wl, _ in WINDOWS:
            x = pd.Series([r[f"{role}_{key}_pct"] for r in ev_rows], dtype=float) / 100
            ex = pd.Series([r[f"{role}_{key}_ex_pp"] for r in ev_rows], dtype=float) / 100
            sp = pd.Series([r[f"spx_{key}_pct"] for r in ev_rows if r[f"{role}_{key}_pct"] is not None], dtype=float) / 100
            s = _summ(x)
            ret_rows.append({"role": label, "window": key, "window_label": wl, **s,
                             "ex_mean_pp": _r(ex.mean() * 100) if ex.notna().any() else None,
                             "ex_median_pp": _r(ex.median() * 100) if ex.notna().any() else None,
                             "beat_pct": _r((ex.dropna() > 0).mean() * 100, 1) if ex.notna().any() else None,
                             "spx_mean_pct": _r(sp.mean() * 100) if len(sp) else None})

    # 평균 추이 (끝까지 데이터가 있는 교체만)
    pdf = pd.DataFrame(path_rows)
    full = pdf.groupby(["no", "role"])["offset"].agg(["min", "max"])
    full = full[(full["min"] <= -PATH_PRE) & (full["max"] >= PATH_POST)].reset_index()[["no", "role"]]
    pdf = pdf.merge(full, on=["no", "role"])
    avg = pdf.groupby(["role", "offset"]).agg(level=("level", "mean"), rel=("rel", "mean"), n=("no", "nunique")).reset_index()
    path = [{"role": r["role"], "offset": int(r["offset"]), "level": _r(r["level"]), "rel": _r(r["rel"]), "n": int(r["n"])}
            for _, r in avg.iterrows()]

    # 1위를 한 번이라도 한 회사들의 주간 시가총액 (그림용)
    tops = sorted({e["new"] for e in events} | {e["old"] for e in events})
    di = caps.index.to_series()
    wk = caps.loc[di.groupby(caps.index.to_period("W-FRI")).transform("max") == di, tops]  # 주마다 마지막 거래일
    cap_rows = [{"date": d.strftime("%Y-%m-%d"), "company": name(t), "ticker": t, "cap_b": _r(v / 1e9, 1),
                 "leader": bool(leader.asof(d) == t)}
                for d, r in wk.iterrows() for t, v in r.items() if pd.notna(v)]
    # 지금 1위 (아직 20거래일을 못 채운 새 1위면 "확정 대기")
    cur = leader.iloc[-1]
    run = 0
    for v in leader.values[::-1]:
        if v != cur:
            break
        run += 1
    confirmed_now = events[-1]["new"] if events else None
    now = [{"date": leader.index[-1].strftime("%Y-%m-%d"), "leader": name(cur), "ticker": cur,
            "since": leader.index[-run].strftime("%Y-%m-%d"), "days": run,
            "confirmed_leader": name(confirmed_now) if confirmed_now else None,
            "pending": bool(cur != confirmed_now), "days_left": max(0, CONFIRM_DAYS - run) if cur != confirmed_now else 0,
            "cap_b": _r(caps[cur].iloc[-1] / 1e9, 1),
            "second": name(caps.iloc[-1].drop(cur).idxmax()), "second_cap_b": _r(caps.iloc[-1].drop(cur).max() / 1e9, 1)}]
    return {"top_events": ev_rows, "top_summary": ret_rows, "top_path": path, "top_caps": cap_rows, "top_now": now}
