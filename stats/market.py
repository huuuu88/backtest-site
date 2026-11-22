"""시장 통계: 나스닥 100(^NDX)·S&P 500(^GSPC) 지수 가격 기준.

분석 기간은 두 지수 공통 기간(나스닥 100 데이터 시작 1985-10-01 ~ 최신)으로 맞춘다 (사용자 지정).
수익률은 지수 가격(배당 미포함) 기준.

1) 홀수·짝수 해 연 수익률 비교 (+ 대통령 임기 4년 주기)
2) 월별 평균 수익률 (+ 계절, 5~10월 vs 11~4월)
3) 대통령선거·중간선거 전 3개월, 후 3·6·12개월 수익률과 평균 추이

차이가 우연인지 보려고 순열검정(라벨을 무작위로 섞어 같은 크기 이상의 차이가 나올 확률)을 쓴다.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

INDICES = {"^NDX": "나스닥 100", "^GSPC": "S&P 500"}
START = pd.Timestamp("1985-10-01")  # 나스닥 100 데이터 시작일 = 공통 기간 시작
RNG_SEED = 7
N_PERM = 20000

CYCLE = {0: "대선 해", 1: "대선 다음 해", 2: "중간선거 해", 3: "대선 전 해"}  # year % 4 (1988 = 대선 해)
SEASON = {12: "겨울", 1: "겨울", 2: "겨울", 3: "봄", 4: "봄", 5: "봄",
          6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을"}


def _r(v, n=2):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)


def perm_pvalue(a, b, n=N_PERM, seed=RNG_SEED) -> float:
    """두 집단 평균 차이의 양측 순열검정 p값."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    obs = abs(a.mean() - b.mean())
    pool = np.concatenate([a, b])
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n):
        rng.shuffle(pool)
        if abs(pool[:len(a)].mean() - pool[len(a):].mean()) >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (n + 1)


def _summ(x: pd.Series) -> dict:
    x = x.dropna()
    return {"n": int(len(x)), "mean_pct": _r(x.mean() * 100), "median_pct": _r(x.median() * 100),
            "win_pct": _r((x > 0).mean() * 100, 1), "best_pct": _r(x.max() * 100), "worst_pct": _r(x.min() * 100),
            "std_pct": _r(x.std() * 100)}


def election_day(year: int) -> pd.Timestamp:
    """11월 첫 월요일 다음 화요일."""
    d = dt.date(year, 11, 1)
    first_mon = d + dt.timedelta(days=(0 - d.weekday()) % 7)
    return pd.Timestamp(first_mon + dt.timedelta(days=1))


def _close_on_or_before(close: pd.Series, d: pd.Timestamp):
    i = close.index.searchsorted(d, side="right") - 1
    return (close.index[i], float(close.iloc[i])) if i >= 0 else (None, None)


def analyze(prices: dict[str, pd.DataFrame]) -> dict[str, list[dict]]:
    annual, parity, monthly, month_sum, season_sum, elections, elec_sum, elec_path = [], [], [], [], [], [], [], []
    for tk, name in INDICES.items():
        c = prices[tk]["Close"]
        c = c[c.index >= START - pd.Timedelta(days=40)]
        last = c.index[-1]

        # ---------------- 1) 연 수익률
        ye = c.groupby(c.index.year).last()
        yr = ye.pct_change().dropna()
        yr = yr[yr.index >= 1986]
        full = yr[yr.index < last.year] if not (last.month == 12 and last.day >= 31) else yr
        for y, v in yr.items():
            annual.append({"index": name, "year": int(y), "ret_pct": _r(v * 100),
                           "parity": "홀수 해" if y % 2 else "짝수 해", "cycle": CYCLE[y % 4],
                           "partial": bool(y not in full.index)})
        odd, even = full[full.index % 2 == 1], full[full.index % 2 == 0]
        p_oe = perm_pvalue(odd.values, even.values)
        for g, x in [("홀수 해", odd), ("짝수 해", even)]:
            parity.append({"index": name, "kind": "홀짝", "group": g, **_summ(x),
                           "cagr_pct": _r(((1 + x).prod() ** (1 / len(x)) - 1) * 100), "p_value": _r(p_oe, 3)})
        for k in [1, 2, 3, 0]:  # 대선 다음 해 → 중간선거 해 → 대선 전 해 → 대선 해
            x = full[full.index % 4 == k]
            rest = full[full.index % 4 != k]
            parity.append({"index": name, "kind": "4년 주기", "group": CYCLE[k], **_summ(x),
                           "cagr_pct": _r(((1 + x).prod() ** (1 / len(x)) - 1) * 100),
                           "p_value": _r(perm_pvalue(x.values, rest.values), 3)})

        # ---------------- 2) 월 수익률
        me = c.groupby([c.index.year, c.index.month]).last()
        mr = me.pct_change().dropna()
        mr.index = pd.to_datetime([f"{y}-{m:02d}-01" for y, m in mr.index])
        mr = mr[mr.index >= pd.Timestamp("1985-11-01")]
        cur_month = pd.Timestamp(last.year, last.month, 1)
        month_done = last >= (cur_month + pd.offsets.BMonthEnd(0))
        mfull = mr if month_done else mr[mr.index < cur_month]
        for d, v in mr.items():
            monthly.append({"index": name, "ym": d.strftime("%Y-%m"), "year": d.year, "month": d.month,
                            "ret_pct": _r(v * 100), "partial": bool(d not in mfull.index)})
        overall = mfull.mean()
        for m in range(1, 13):
            x = mfull[mfull.index.month == m]
            rest = mfull[mfull.index.month != m]
            month_sum.append({"index": name, "month": m, "label": f"{m}월", "season": SEASON[m], **_summ(x),
                              "diff_pp": _r((x.mean() - overall) * 100), "p_value": _r(perm_pvalue(x.values, rest.values), 3)})
        summer = mfull[mfull.index.month.isin([6, 7, 8])]
        winter = mfull[mfull.index.month.isin([12, 1, 2])]
        p_sw = perm_pvalue(summer.values, winter.values)
        for g, months in [("여름 (6~8월)", [6, 7, 8]), ("겨울 (12~2월)", [12, 1, 2]), ("봄 (3~5월)", [3, 4, 5]),
                          ("가을 (9~11월)", [9, 10, 11])]:
            x = mfull[mfull.index.month.isin(months)]
            season_sum.append({"index": name, "kind": "계절", "group": g, **_summ(x),
                               "p_value": _r(p_sw, 3) if months[0] in (6, 12) else None})
        # 5~10월 vs 11~4월: 해마다 6개월 묶음 수익률
        hi = (1 + mfull).groupby([(mfull.index - pd.DateOffset(months=4)).year,
                                  mfull.index.month.isin([5, 6, 7, 8, 9, 10])]).agg(["prod", "count"])
        hi = hi[hi["count"] == 6]["prod"] - 1
        may_oct = hi.xs(True, level=1)
        nov_apr = hi.xs(False, level=1)
        p_half = perm_pvalue(may_oct.values, nov_apr.values)
        for g, x in [("5~10월 (6개월 합계)", may_oct), ("11~4월 (6개월 합계)", nov_apr)]:
            season_sum.append({"index": name, "kind": "반년", "group": g, **_summ(x), "p_value": _r(p_half, 3)})

        # ---------------- 3) 선거
        windows = [("pre3m", -3), ("post3m", 3), ("post6m", 6), ("post12m", 12)]
        rows_by_type = {"대통령선거": [], "중간선거": []}
        for y in range(1986, last.year + 1, 2):
            ed = election_day(y)
            if ed > last:
                continue
            typ = "대통령선거" if y % 4 == 0 else "중간선거"
            bd, bc = _close_on_or_before(c, ed)
            row = {"index": name, "year": y, "type": typ, "date": ed.strftime("%Y-%m-%d"), "base_date": bd.strftime("%Y-%m-%d")}
            for key, mo in windows:
                td = ed + pd.DateOffset(months=mo)
                if td > last:
                    row[key + "_pct"] = None
                    continue
                _, v = _close_on_or_before(c, td)
                row[key + "_pct"] = _r(((bc / v - 1) if mo < 0 else (v / bc - 1)) * 100)
            elections.append(row)
            rows_by_type[typ].append(row)
            # 추이: 선거일 = 100, 거래일 -63 ~ +252
            i0 = c.index.get_loc(bd)
            for off in range(-63, 253):
                j = i0 + off
                if 0 <= j < len(c):
                    elec_path.append({"index": name, "type": typ, "year": y, "offset": off,
                                      "level": float(c.iloc[j] / bc * 100)})
        # 평소 (아무 날이나 기준으로 잡았을 때) 같은 기간 수익률 평균
        cc = c[c.index >= START]
        base = {}
        for key, mo in windows:
            vals = []
            for d0 in cc.index[::5]:  # 주 1회 표본
                td = d0 + pd.DateOffset(months=mo)
                if td > last or td < cc.index[0]:
                    continue
                _, v = _close_on_or_before(cc, td)
                b0 = float(cc.loc[d0])
                vals.append((b0 / v - 1) if mo < 0 else (v / b0 - 1))
            base[key] = pd.Series(vals)
        for typ, rows in [("대통령선거", rows_by_type["대통령선거"]), ("중간선거", rows_by_type["중간선거"]),
                          ("전체 선거", rows_by_type["대통령선거"] + rows_by_type["중간선거"])]:
            for key, mo in windows:
                x = pd.Series([r[key + "_pct"] for r in rows if r[key + "_pct"] is not None], dtype=float) / 100
                elec_sum.append({"index": name, "type": typ, "window": key,
                                 "window_label": {"pre3m": "선거 전 3개월", "post3m": "선거 후 3개월",
                                                  "post6m": "선거 후 6개월", "post12m": "선거 후 1년"}[key],
                                 **_summ(x), "base_mean_pct": _r(base[key].mean() * 100),
                                 "base_win_pct": _r((base[key] > 0).mean() * 100, 1)})

    # 추이 평균 (선거 종류·지수·거래일별 평균, 끝까지 데이터가 있는 선거만)
    pdf = pd.DataFrame(elec_path)
    full_ids = pdf.groupby(["index", "type", "year"])["offset"].max()
    full_ids = full_ids[full_ids >= 252].reset_index()[["index", "type", "year"]]
    pdf = pdf.merge(full_ids, on=["index", "type", "year"])
    avg = pdf.groupby(["index", "type", "offset"])["level"].agg(["mean", "count"]).reset_index()
    path = [{"index": r["index"], "type": r["type"], "offset": int(r["offset"]), "level": _r(r["mean"]), "n": int(r["count"])}
            for _, r in avg.iterrows()]
    return {"annual": annual, "parity": parity, "monthly": monthly, "month_summary": month_sum,
            "season": season_sum, "elections": elections, "election_summary": elec_sum, "election_path": path}
