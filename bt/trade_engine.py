"""들어갔다 나오는(in/out) 전략용 거래 엔진 — 계좌 전액을 매번 굴린다 (2026-12-06, 래리 윌리엄스 백테스트).

기존 bt/engine.py 는 "신호마다 정해진 금액을 더 사서 쌓는" 적립식이라, 사고팔며 전액을 회전하는 전략은 여기서 계산한다.

- 시작 금액 START_CASH 로 시작, 거래마다 계좌 전액으로 사고 전액을 판다 (복리).
- 비용: 사고팔 때마다 거래 금액의 COST (수수료 + 슬리피지).
- 소수점 매매 허용, 세금·배당 별도 없음 (수정주가라 배당은 가격에 반영됨).
- 거래(trade) = {entry_date, entry_px, entry_at, exit_date, exit_px, exit_at}. at 은 "open"/"close"/"intraday".
  전략 함수가 겹치지 않는 거래를 시간 순서로 만든다 (같은 날 시가 청산 뒤 장중 재진입은 허용).
- 평가액: 매일 종가 기준. 종가에 들고 있으면 수량×종가, 아니면 현금.
"""
from __future__ import annotations

import math

import pandas as pd

START_CASH = 10_000.0
COST = 0.0005  # 거래당(한쪽) 0.05%


def _mdd(eq: pd.Series) -> tuple[float, str | None, str | None]:
    peak = eq.cummax()
    dd = eq / peak - 1
    if dd.min() >= 0:
        return 0.0, None, None
    trough = dd.idxmin()
    pk = eq.loc[:trough].idxmax()
    return float(dd.min()), pk.strftime("%Y-%m-%d"), trough.strftime("%Y-%m-%d")


def _cagr(eq: pd.Series, start_value: float) -> float | None:
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    if yrs <= 0 or eq.iloc[-1] <= 0:
        return None
    return (eq.iloc[-1] / start_value) ** (1 / yrs) - 1


def equity_curve(px: pd.DataFrame, trades: list[dict], start: pd.Timestamp,
                 cash0: float = START_CASH, cost: float = COST) -> tuple[pd.Series, list[dict], pd.Series]:
    """거래 목록 → (일별 평가액, 수익률이 붙은 거래 목록, 그날 시장에 있었는지)."""
    cal = px.index[px.index >= start]
    close = px["Close"]
    eq = pd.Series(math.nan, index=cal)
    inmk = pd.Series(False, index=cal)
    cash = cash0
    eq.iloc[0] = cash
    done = []
    for t in trades:
        e, x = t["entry_date"], t["exit_date"]
        shares = cash * (1 - cost) / t["entry_px"]
        held = cal[(cal >= e) & (cal < x)]  # 이 날들 종가에는 들고 있음 (그 사이 빈 날은 직전 현금으로 채움)
        eq.loc[held] = shares * close.loc[held]
        inmk.loc[cal[(cal >= e) & (cal <= x)]] = True
        new_cash = shares * t["exit_px"] * (1 - cost)
        done.append({**t, "ret": new_cash / cash - 1, "value_after": new_cash})
        cash = new_cash
        if x in eq.index:
            eq.loc[x] = cash  # 같은 날 다시 들어가면 다음 거래가 덮어씀
    eq = eq.ffill()
    return eq, done, inmk


def summarize(px: pd.DataFrame, trades: list[dict], start: pd.Timestamp,
              cash0: float = START_CASH, cost: float = COST) -> dict:
    eq, done, inmk = equity_curve(px, trades, start, cash0, cost)
    mdd, pk, tr = _mdd(eq)
    cagr = _cagr(eq, cash0)
    wins = [t for t in done if t["ret"] > 0]
    # 매수 보유: 첫 거래일 시가에 전액 매수, 마지막 종가까지 보유 (매수 비용만, 매도는 하지 않음)
    cal = eq.index
    o0 = px.loc[cal[0], "Open"]
    bh = cash0 * (1 - cost) / o0 * px.loc[cal, "Close"]
    bh_mdd, bh_pk, bh_tr = _mdd(pd.concat([pd.Series([cash0], index=[cal[0] - pd.Timedelta(days=1)]), bh]))
    bh_cagr = _cagr(bh, cash0)
    yearly = []
    prev, prev_bh = cash0, cash0
    for y, g in eq.groupby(eq.index.year):
        end, end_bh = g.iloc[-1], bh.loc[g.index[-1]]
        yearly.append({"year": int(y), "ret": end / prev - 1, "bh_ret": end_bh / prev_bh - 1,
                       "value_end": float(end), "bh_value_end": float(end_bh),
                       "n_trades": sum(1 for t in done if t["entry_date"].year == y)})
        prev, prev_bh = end, end_bh
    return {
        "start": cal[0].strftime("%Y-%m-%d"), "end": cal[-1].strftime("%Y-%m-%d"),
        "final": float(eq.iloc[-1]), "ret": float(eq.iloc[-1] / cash0 - 1), "cagr": cagr,
        "mdd": mdd, "mdd_peak": pk, "mdd_trough": tr,
        "calmar": None if not cagr or not mdd else cagr / abs(mdd),
        "n_trades": len(done), "win_rate": len(wins) / len(done) if done else None,
        "avg_trade": sum(t["ret"] for t in done) / len(done) if done else None,
        "exposure": float(inmk.mean()),
        "bh_final": float(bh.iloc[-1]), "bh_ret": float(bh.iloc[-1] / cash0 - 1), "bh_cagr": bh_cagr,
        "bh_mdd": bh_mdd, "bh_calmar": None if not bh_cagr or not bh_mdd else bh_cagr / abs(bh_mdd),
        "equity": eq, "bh": bh, "trades": done, "yearly": yearly,
    }
