"""신호 기반 적립식 매수(조건 충족 시 정액 매수 후 보유) 백테스트 엔진.

실행 규칙 (모든 전략 공통, 페이지에 명시):
- 신호는 그날 장 마감 후 확정된 값으로 판단한다 (예: 공포탐욕지수 종가 기준).
- 매수는 신호일 '다음 거래일 시가'에 체결한다 (미래 정보 사용 방지).
- 소수점 주식 매수 허용, 수수료·세금·환율 미반영, 매도 없음(끝까지 보유).
- 주가는 수정주가(분할·배당 반영).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class Indicator:
    name: str                      # 차트 제목
    series: pd.Series              # date 인덱스 값
    bands: list[dict] = field(default_factory=list)  # [{"from":0,"to":25,"label":"Extreme Fear"}]


@dataclass
class Strategy:
    id: str
    group: str
    title: str
    summary: str
    rules: list[tuple[str, str]]
    tickers: list[str]
    amount: float                  # 신호 1회당, 종목당 매수 금액(USD)
    start: pd.Timestamp            # 분석 시작일
    signal_dates: pd.DatetimeIndex  # 조건 충족일(장 마감 기준)
    indicator: Indicator | None = None
    short: str = ""                # 탭에 쓰는 짧은 이름
    indicator_key: str | None = None  # 대시보드 지표 데이터 이름 (예: "fear_greed")
    currency: str = "USD"          # "KRW" 면 주가를 그날 원/달러 환율로 환산해 원화로 계산
    tab: str = ""                  # 대시보드 탭 id (같은 탭의 전략들을 나란히 비교)
    sell_fracs: pd.Series | None = None   # 매도 신호일 → 그날 보유 수량 대비 매도 비율 (None 이면 매도 없음)
    # 시총 1위 계좌(tickers=["TOP1"])만 씀: 날짜 → 그날 확정된 시총 1위 티커, 보유 종목별 매도 비율(신호일 기준)
    leader: pd.Series | None = None
    sell_by: dict[str, pd.Series] | None = None


TOP1 = "TOP1"  # 매수 신호일의 확정 시총 1위를 사는 계좌. 1위가 바뀌어도 이전 1위 주식은 그대로 보유


# ---------------------------------------------------------------- metrics
def xirr(dates: list[pd.Timestamp], flows: list[float]) -> float | None:
    """연환산 내부수익률(돈의 가중 수익률). 매수 = 음수, 최종 평가액 = 양수."""
    if len(flows) < 2 or not any(f < 0 for f in flows) or not any(f > 0 for f in flows):
        return None
    t0 = min(dates)
    years = np.array([(d - t0).days / 365.25 for d in dates])
    cf = np.array(flows, dtype=float)

    def npv(r):
        return float(np.sum(cf / (1 + r) ** years))

    lo, hi = -0.9999, 100.0
    if npv(lo) * npv(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def _daily(px: pd.DataFrame, buys: pd.DataFrame, start, end) -> pd.DataFrame:
    idx = px.index[(px.index >= start) & (px.index <= end)]
    if buys.empty:
        inv = pd.Series(0.0, index=idx)
        sh = pd.Series(0.0, index=idx)
    else:
        g = buys.groupby("exec_date")[["amount", "shares"]].sum()
        inv = g["amount"].reindex(idx, fill_value=0).cumsum()
        sh = g["shares"].reindex(idx, fill_value=0).cumsum()
    value = sh * px["Close"].reindex(idx)
    contrib = inv.diff().fillna(inv)                                  # 그날 새로 넣은 돈
    open_old = sh.shift(1, fill_value=0) * px["Open"].reindex(idx)    # 전날까지 보유분의 시가 평가액
    return pd.DataFrame({"invested": inv, "shares": sh, "value": value, "contrib": contrib, "open_old": open_old,
                         "cash": 0.0})


def _simulate(px: pd.DataFrame, buys: pd.DataFrame, sells: pd.Series, start, end):
    """매도가 있는 계좌를 하루씩 계산한다.
    - 매도: 체결일 시가에 그날 보유 수량의 sells[체결일] 비율만큼 판다. 판 돈은 현금(이자 없음)으로 둔다.
    - 매수: 체결일 시가에 정해진 금액만큼 사되, 현금이 있으면 먼저 쓰고 모자라는 만큼만 새 돈을 넣는다.
    invested = 밖에서 새로 넣은 돈 누계, value = 주식 평가액 + 현금.
    반환: (일별 표, 새 돈 흐름 표(exec_date, amount), 매도 내역 리스트)"""
    idx = px.index[(px.index >= start) & (px.index <= end)]
    buy_amt = buys.groupby("exec_date")["amount"].sum() if len(buys) else pd.Series(dtype=float)
    sh = cash = inv = 0.0
    rows, ext, sold = [], [], []
    for d in idx:
        o, c = float(px.at[d, "Open"]), float(px.at[d, "Close"])
        open_old = sh * o + cash
        f = float(sells.get(d, 0.0))
        if f > 0 and sh > 0:
            q = sh * min(f, 1.0)
            sh -= q
            cash += q * o
            sold.append({"exec_date": d, "price": o, "shares": q, "amount": q * o, "frac": f})
        new = 0.0
        a = float(buy_amt.get(d, 0.0))
        if a:
            use = min(cash, a)
            cash -= use
            new = a - use
            sh += a / o
            if new > 0:
                ext.append({"exec_date": d, "amount": new})
        inv += new
        rows.append({"invested": inv, "shares": sh, "value": sh * c + cash, "contrib": new,
                     "open_old": open_old, "cash": cash})
    return (pd.DataFrame(rows, index=idx), pd.DataFrame(ext, columns=["exec_date", "amount"]), sold)


def _sell_exec(px_index: pd.DatetimeIndex, sc: pd.Series, start, end):
    """매도 신호(신호일 → 비율)를 체결일(다음 거래일) → 비율로 옮긴다. 같은 체결일로 모이면 1 - Π(1 - f)."""
    sc = sc[sc.index >= start]
    sp = px_index.searchsorted(sc.index, side="right")
    ok = sp < len(px_index)
    keep = pd.Series(1 - sc.values[ok], index=px_index[sp[ok]]).groupby(level=0).prod()
    out = 1 - keep
    sig_of = pd.Series(sc.index[ok], index=px_index[sp[ok]]).groupby(level=0).first()
    return out[out.index <= end], sig_of


def _simulate_multi(pxs: dict[str, pd.DataFrame], cal: pd.DatetimeIndex, buys: pd.DataFrame,
                    sells: dict[str, pd.Series], start, end):
    """여러 종목을 한 계좌에 담는 계산 (시총 1위 계좌). _simulate 와 같은 규칙을 종목마다 적용한다.
    - 매도: 체결일 시가에 그 종목 보유 수량의 sells[종목][체결일] 비율만큼 판다. 판 돈은 계좌 현금.
    - 매수: buys 의 stock 을 체결일 시가에 산다. 현금을 먼저 쓰고 모자라는 만큼만 새 돈.
    반환: (일별 표, 새 돈 흐름 표, 매도 내역, 마지막 날 보유 수량)"""
    idx = cal[(cal >= start) & (cal <= end)]
    op = {u: px["Open"].reindex(idx).ffill() for u, px in pxs.items()}
    cl = {u: px["Close"].reindex(idx).ffill() for u, px in pxs.items()}
    by_day = buys.groupby("exec_date") if len(buys) else None
    days = set(buys["exec_date"]) if len(buys) else set()
    sh = {u: 0.0 for u in pxs}
    cash = inv = 0.0
    rows, ext, sold = [], [], []
    for d in idx:
        open_old = sum(q * float(op[u][d]) for u, q in sh.items() if q) + cash
        for u, q in sh.items():
            f = float(sells.get(u, pd.Series(dtype=float)).get(d, 0.0))
            if f > 0 and q > 0:
                o = float(op[u][d])
                x = q * min(f, 1.0)
                sh[u] -= x
                cash += x * o
                sold.append({"exec_date": d, "stock": u, "price": o, "shares": x, "amount": x * o, "frac": f})
        new = 0.0
        if d in days:
            for _, b in by_day.get_group(d).iterrows():
                a = float(b["amount"])
                use = min(cash, a)
                cash -= use
                new += a - use
                sh[b["stock"]] += a / float(op[b["stock"]][d])
            if new > 0:
                ext.append({"exec_date": d, "amount": new})
        inv += new
        value = sum(q * float(cl[u][d]) for u, q in sh.items() if q) + cash
        rows.append({"invested": inv, "shares": 0.0, "value": value, "contrib": new, "open_old": open_old, "cash": cash})
    return pd.DataFrame(rows, index=idx), pd.DataFrame(ext, columns=["exec_date", "amount"]), sold, sh


def _top1_account(s, prices, sig, end, pending):
    """시총 1위 계좌: 신호일마다 그날 확정 1위를 사고, 이전 1위 주식은 계속 보유한다.
    월 적립 비교도 같은 규칙(매월 첫 거래일, 전 거래일에 확정된 1위)으로 산다."""
    pxs = {u: px for u, px in prices.items() if u != TOP1}
    cal = pd.DatetimeIndex(sorted(set().union(*[px.index for px in pxs.values()])))
    cal = cal[cal <= end]
    pos = cal.searchsorted(sig, side="right")
    rows = []
    for sd, p in zip(sig, pos):
        if p >= len(cal):
            pending.append(sd.strftime("%Y-%m-%d"))
            continue
        u = s.leader.asof(sd)
        price = float(pxs[u].at[cal[p], "Open"])
        rows.append({"signal_date": sd, "exec_date": cal[p], "ticker": TOP1, "stock": u,
                     "price": price, "amount": s.amount, "shares": s.amount / price})
    buys = pd.DataFrame(rows, columns=["signal_date", "exec_date", "ticker", "stock", "price", "amount", "shares"])
    sells, sig_of = {}, {}
    for u, sc in (s.sell_by or {}).items():
        if u in pxs:
            sells[u], sig_of[u] = _sell_exec(pxs[u].index, sc, s.start, end)
    daily, ext, sold, held = _simulate_multi(pxs, cal, buys, sells, s.start, end)
    for x in sold:
        x.update(ticker=TOP1, signal_date=sig_of[x["stock"]][x["exec_date"]])
    return cal, rows, buys, daily, ext, sold, held, pxs


def _top1_dca(s, pxs, cal, total, end):
    idx = cal[(cal >= s.start) & (cal <= end)]
    firsts = pd.Series(idx, index=idx).groupby(idx.to_period("M")).first()
    per = total / len(firsts) if len(firsts) else 0
    rows = []
    for d in firsts.values:
        d = pd.Timestamp(d)
        i = cal.get_loc(d)
        u = s.leader.asof(cal[i - 1] if i > 0 else d)  # 전 거래일 장 마감에 확정된 1위
        o = float(pxs[u].at[d, "Open"])
        rows.append({"exec_date": d, "stock": u, "amount": per, "shares": per / o})
    buys = pd.DataFrame(rows, columns=["exec_date", "stock", "amount", "shares"])
    daily, _, _, _ = _simulate_multi(pxs, cal, buys, {}, s.start, end)
    return buys, daily


def twr_index(d: pd.DataFrame) -> pd.Series:
    """수익률 지수(시간가중, 펀드 기준가 방식). 새로 넣은 돈의 효과를 빼고 보유분의 가격 변동만 잇는다.
    하루를 '전날 종가→당일 시가(기존 보유분)'와 '당일 시가→종가(기존+신규 매수분)'로 나눠 곱한다.
    첫 매수일 시가 = 1."""
    out, level, prev, started = [], 1.0, 0.0, False
    for v, c, oo in zip(d["value"], d["contrib"], d["open_old"]):
        if not started:
            if c > 0:
                started, level = True, v / c
            out.append(level if started else np.nan)
            prev = v
            continue
        r1 = oo / prev if prev > 0 else 1.0
        base = oo + c
        r2 = v / base if base > 0 else 1.0
        level *= r1 * r2
        out.append(level)
        prev = v
    return pd.Series(out, index=d.index)


def mdd_info(nav: pd.Series) -> dict:
    """수익률 지수의 최대 낙폭(MDD), 고점일, 저점일, 회복일(없으면 None)."""
    nav = nav.dropna()
    if nav.empty:
        return {"mdd": None, "mdd_peak": None, "mdd_trough": None, "mdd_recovered": None}
    dd = nav / nav.cummax() - 1
    trough = dd.idxmin()
    peak = nav[:trough].idxmax()
    after = nav[trough:]
    rec = after[after >= nav[peak]]
    f = lambda d: d.strftime("%Y-%m-%d")
    return {"mdd": float(dd.min()), "mdd_peak": f(peak), "mdd_trough": f(trough),
            "mdd_recovered": f(rec.index[0]) if len(rec) else None}


def _summary(buys: pd.DataFrame, daily: pd.DataFrame, end_date) -> dict:
    invested = float(daily["invested"].iloc[-1])
    value = float(daily["value"].iloc[-1])
    flows_d = list(buys["exec_date"]) + [end_date]
    flows = list(-buys["amount"]) + [value]
    ret_path = (daily["value"] / daily["invested"] - 1).where(daily["invested"] > 0)
    worst_date = ret_path.idxmin() if ret_path.notna().any() else None
    nav = twr_index(daily).dropna()
    mi = mdd_info(nav)
    # CAGR: 수익률 지수의 연평균 성장률 (첫 매수일 시가 = 1 부터 마지막 날까지). 칼마 = CAGR / |MDD|.
    cagr = None
    if len(nav) > 1:
        yrs = (nav.index[-1] - nav.index[0]).days / 365.25
        cagr = float(nav.iloc[-1]) ** (1 / yrs) - 1 if yrs > 0 else None
    calmar = cagr / abs(mi["mdd"]) if cagr is not None and mi["mdd"] else None
    return {
        "invested": invested,
        "value": value,
        "profit": value - invested,
        "ret": value / invested - 1 if invested else None,
        "xirr": xirr(flows_d, flows) if invested else None,
        "worst_ret": float(ret_path.min()) if worst_date is not None else None,
        "worst_date": worst_date.strftime("%Y-%m-%d") if worst_date is not None else None,
        "cagr": cagr, "calmar": calmar,
        **mi,
    }


def _monthly_dca(px: pd.DataFrame, total: float, start, end) -> pd.DataFrame:
    """비교용: 같은 총액을 분석기간 매월 첫 거래일 시가에 균등 분할 매수."""
    idx = px.index[(px.index >= start) & (px.index <= end)]
    firsts = pd.Series(idx, index=idx).groupby(idx.to_period("M")).first()
    per = total / len(firsts) if len(firsts) else 0
    opens = px["Open"].reindex(firsts.values)
    return pd.DataFrame({"exec_date": firsts.values, "amount": per, "shares": per / opens.values})


# ---------------------------------------------------------------- run
def run(strategy: Strategy, prices: dict[str, pd.DataFrame]) -> dict:
    s = strategy
    end = min(px.index[-1] for t, px in prices.items() if t in s.tickers or TOP1 in s.tickers)
    sig = s.signal_dates[(s.signal_dates >= s.start)].sort_values()

    per_ticker, daily_by_t, dca_by_t, trades, pending = [], {}, {}, [], []
    ext_all, sells_out = [], []
    dca_buys_by_t = {}
    for t in s.tickers:
        if t == TOP1:
            cal, rows, buys, daily, ext, sold, held, pxs = _top1_account(s, prices, sig, end, pending)
            sells_out += sold
            ext_all.append(ext)
            info = _summary(ext, daily, end)
            dca_buys, dca_daily = _top1_dca(s, pxs, cal, info["invested"], end)
            dca = _summary(dca_buys, dca_daily, end) if info["invested"] else {}
            per_ticker.append({
                "ticker": t, "n_buys": len(buys), "shares": 0.0,
                "n_sells": len(sold), "cash": float(daily["cash"].iloc[-1]),
                "sold_total": sum(x["amount"] for x in sold), "avg_cost": None, "last_price": None,
                "holdings": [{"stock": u, "shares": q, "value": q * float(pxs[u]["Close"].asof(end))}
                             for u, q in held.items() if q > 1e-12],
                "bought": buys.groupby("stock")["amount"].sum().to_dict() if len(buys) else {},
                **info,
                "dca_value": dca.get("value"), "dca_ret": dca.get("ret"), "dca_xirr": dca.get("xirr"),
                "dca_mdd": dca.get("mdd"),
            })
            daily_by_t[t], dca_by_t[t], dca_buys_by_t[t] = daily, dca_daily, dca_buys
            trades += rows
            continue
        px = prices[t]
        pos = px.index.searchsorted(sig, side="right")  # 신호일 다음 거래일
        rows = []
        for sd, p in zip(sig, pos):
            if p >= len(px.index) or px.index[p] > end:
                if t == s.tickers[0]:
                    pending.append(sd.strftime("%Y-%m-%d"))
                continue
            price = float(px["Open"].iloc[p])
            rows.append({"signal_date": sd, "exec_date": px.index[p], "ticker": t,
                         "price": price, "amount": s.amount, "shares": s.amount / price})
        buys = pd.DataFrame(rows, columns=["signal_date", "exec_date", "ticker", "price", "amount", "shares"])
        if s.sell_fracs is not None:
            sc = s.sell_fracs[(s.sell_fracs.index >= s.start)]
            sp = px.index.searchsorted(sc.index, side="right")
            ok = sp < len(px.index)
            # 같은 체결일로 모이는 매도는 차례로 판 것으로 합친다: 1 - Π(1 - f)
            keep = pd.Series(1 - sc.values[ok], index=px.index[sp[ok]]).groupby(level=0).prod()
            sell_exec = 1 - keep
            sell_exec = sell_exec[sell_exec.index <= end]
            sig_of = pd.Series(sc.index[ok], index=px.index[sp[ok]]).groupby(level=0).first()
            daily, ext, sold = _simulate(px, buys, sell_exec, s.start, end)
            for x in sold:
                x.update(ticker=t, signal_date=sig_of[x["exec_date"]])
            sells_out += sold
        else:
            daily, ext = _daily(px, buys, s.start, end), buys[["exec_date", "amount"]]
        ext_all.append(ext)
        info = _summary(ext, daily, end)

        dca_buys = _monthly_dca(px, info["invested"], s.start, end)
        dca_buys_by_t[t] = dca_buys
        dca_daily = _daily(px, dca_buys, s.start, end)
        dca = _summary(dca_buys, dca_daily, end) if info["invested"] else {}

        shares = float(daily["shares"].iloc[-1])
        bought = float(buys["shares"].sum()) if len(buys) else 0.0
        per_ticker.append({
            "ticker": t, "n_buys": len(buys), "shares": shares,
            "n_sells": sum(1 for x in sells_out if x["ticker"] == t),
            "cash": float(daily["cash"].iloc[-1]),
            "sold_total": sum(x["amount"] for x in sells_out if x["ticker"] == t),
            "avg_cost": float(buys["amount"].sum()) / bought if bought else None,  # 평균 매수 단가
            "last_price": float(px["Close"].loc[end]),
            **info,
            "dca_value": dca.get("value"), "dca_ret": dca.get("ret"), "dca_xirr": dca.get("xirr"),
            "dca_mdd": dca.get("mdd"),
        })
        daily_by_t[t], dca_by_t[t] = daily, dca_daily
        trades += rows

    # 포트폴리오 합산 (종목별 거래일 차이는 직전 값으로 채움)
    idx = sorted(set().union(*[d.index for d in daily_by_t.values()]))
    def _sum(frames):
        out = 0
        for d in frames:
            a = d[["invested", "value"]].reindex(idx).ffill().fillna(0)
            b = d[["contrib", "open_old"]].reindex(idx).fillna(0)
            out = out + pd.concat([a, b], axis=1)
        return out
    port = _sum(daily_by_t.values())
    dca_port = _sum(dca_by_t.values())
    all_buys = pd.DataFrame(trades, columns=["signal_date", "exec_date", "ticker", "price", "amount", "shares"])
    all_ext = pd.concat(ext_all) if ext_all else pd.DataFrame(columns=["exec_date", "amount"])
    total = _summary(all_ext, port.assign(shares=0), end)
    nav, dca_nav = twr_index(port), twr_index(dca_port)
    dca_all = pd.concat([dca_buys_by_t[t] for t in s.tickers]) if total["invested"] else pd.DataFrame()
    dca_total = _summary(dca_all, dca_port, end) if total["invested"] else {}

    # 연도별
    # ret_year: 그해 수익률 = 수익률 지수의 (그해 말 / 직전 해 말) - 1. 새로 넣은 돈의 효과는 빠진다.
    #           첫 매수가 있던 해는 첫 매수일 시가(지수 1)부터 계산.
    yearly = []
    nav_prev = 1.0
    for y, g in port.groupby(pd.DatetimeIndex(port.index).year):
        n_sig = int(((sig.year == y) & (sig <= end)).sum())
        last = g.iloc[-1]
        nav_end = nav.reindex(g.index).dropna()
        ret_year = float(nav_end.iloc[-1] / nav_prev - 1) if len(nav_end) else None
        if len(nav_end):
            nav_prev = float(nav_end.iloc[-1])
        yearly.append({
            "year": int(y), "n_signals": n_sig,
            "invested_year": float(g["contrib"].sum()),  # 그해 새로 넣은 돈
            "invested_cum": float(last["invested"]), "value_end": float(last["value"]),
            "ret_cum": float(last["value"] / last["invested"] - 1) if last["invested"] else None,
            "ret_year": ret_year,
        })

    fmt = lambda ix: [d.strftime("%Y-%m-%d") for d in pd.DatetimeIndex(ix)]
    ind = None
    if s.indicator is not None:
        iser = s.indicator.series[(s.indicator.series.index >= s.start) & (s.indicator.series.index <= end)]
        sig_in = sig[sig <= end]
        ind = {"name": s.indicator.name, "dates": fmt(iser.index),
               "values": [round(float(v), 2) for v in iser.values], "bands": s.indicator.bands,
               "signal_dates": fmt(sig_in),
               "signal_values": [round(float(s.indicator.series.get(d, np.nan)), 2) for d in sig_in]}

    def r(v):
        return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 4)

    ret_by_t = {}
    for t, d in daily_by_t.items():
        rr = (d["value"] / d["invested"] - 1).where(d["invested"] > 0).reindex(idx)
        ret_by_t[t] = [None if pd.isna(v) else round(float(v), 4) for v in rr]

    trades_out = sorted(
        ({"signal_date": x["signal_date"].strftime("%Y-%m-%d"), "exec_date": x["exec_date"].strftime("%Y-%m-%d"),
          "ticker": x["ticker"], "stock": x.get("stock", x["ticker"]), "price": round(x["price"], 4), "amount": x["amount"],
          "shares": round(x["shares"], 6),
          "indicator": r(s.indicator.series.get(x["signal_date"])) if s.indicator is not None else None}
         for x in trades), key=lambda z: (z["exec_date"], s.tickers.index(z["ticker"])))

    return {
        "id": s.id, "group": s.group, "title": s.title, "summary": s.summary,
        "short": s.short or s.title, "indicator_key": s.indicator_key, "currency": s.currency, "tab": s.tab or s.id,
        "rules": [list(x) for x in s.rules], "tickers": s.tickers, "amount": s.amount,
        "period": {"start": idx[0].strftime("%Y-%m-%d"), "end": end.strftime("%Y-%m-%d")},
        "kpi": {**{k: (r(v) if not isinstance(v, str) else v) for k, v in total.items()},
                "n_signals": int((sig <= end).sum()), "n_buys": len(all_buys),
                "dca_value": r(dca_total.get("value")), "dca_ret": r(dca_total.get("ret")),
                "dca_xirr": r(dca_total.get("xirr")),
                **{f"dca_{k}": (r(v) if isinstance(v, float) else v) for k, v in dca_total.items() if k.startswith("mdd")}},
        "per_ticker": [{k: (r(v) if isinstance(v, float) else v) for k, v in p.items()} for p in per_ticker],
        "series": {"dates": fmt(idx),
                   "invested": [round(float(v), 2) for v in port["invested"]],
                   "value": [round(float(v), 2) for v in port["value"]],
                   "dca_value": [round(float(v), 2) for v in dca_port["value"]],
                   "dca_invested": [round(float(v), 2) for v in dca_port["invested"]],
                   "dd": [None if pd.isna(v) else round(float(v), 4) for v in (nav / nav.cummax() - 1)],
                   "dca_dd": [None if pd.isna(v) else round(float(v), 4) for v in (dca_nav / dca_nav.cummax() - 1)],
                   "ret_by_ticker": ret_by_t},
        "indicator": ind,
        "yearly": [{k: (r(v) if isinstance(v, float) else v) for k, v in y.items()} for y in yearly],
        "trades": trades_out,
        "sells": [{"signal_date": x["signal_date"].strftime("%Y-%m-%d"), "exec_date": x["exec_date"].strftime("%Y-%m-%d"),
                   "ticker": x["ticker"], "stock": x.get("stock", x["ticker"]), "price": round(x["price"], 4), "shares": round(x["shares"], 6),
                   "amount": round(x["amount"], 2), "frac": round(x["frac"], 6),
                   "indicator": r(s.indicator.series.get(x["signal_date"])) if s.indicator is not None else None}
                  for x in sells_out],
        "pending": pending,
    }
