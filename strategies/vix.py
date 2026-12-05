"""VIX 기반 전략 (2026-12-06 사용자 지정).

공포탐욕지수 전략의 VIX 판:
- 매수: VIX 종가가 20 아래에 있다가 20 이상으로 올라선 날에만 (20을 넘는 날)
- 공탐 "60 이상(탐욕)"은 VIX "15 이하"로 바꿔 매도한다.
  · 단계 매도: VIX 15 이하에서 15·14·13…(1 간격) 단계에 처음 닿는 날마다 보유 수량의 5%. 15를 넘으면 초기화
  · 신고가 매도: VIX 매수 뒤 종가가 상장 이후 최고 종가에 다시 닿으면 50%, 다음 날부터 VIX 15 이하인 날마다 2%,
    15를 넘으면 멈춤, 다음 VIX 매수가 있어야 다시 장전
매수만 하는 탭은 만들지 않았다 (사용자 선택: 단계 매도·신고가 매도 두 탭).
20 판의 MDD가 깊어 사용자가 30·40·50도 보자고 했고, 그 뒤 40·50은 매수 횟수가 너무 적어 뺐다. 기준마다 두 탭씩 (매도 규칙은 같음).
"""
from __future__ import annotations

import pandas as pd

from bt.engine import TOP1, Indicator, Strategy

from .fear_greed import CURRENCY, TICKERS, TOP1_RULE, top1_kwargs

BUY_LEVEL = 20
BUY_LEVELS = (20, 30)  # 2026-12-06 사용자 지정: 20·30·40·50 을 만들었다가, 40·50 은 매수 횟수가 너무 적어(8번·3번) 사용자가 정리를 지시
SELL_START, SELL_STEP = 15, 1
ATH_FIRST, ATH_DAILY, ATH_EXIT = 0.50, 0.02, 15

VIX_BANDS = [  # 차트 음영용
    {"from": 0, "to": SELL_START, "label": f"{SELL_START} 이하"},
    {"from": BUY_LEVEL, "to": 100, "label": f"{BUY_LEVEL} 이상"},
]
TAIL_RULES = [
    ("기간", "2020-01-01부터 최신 거래일까지"),
    ("지수", "CBOE VIX (야후 파이낸스 ^VIX 종가)"),
]


def cross_up(vix: pd.Series, level=BUY_LEVEL) -> pd.DatetimeIndex:
    """전날 종가가 level 미만이고 그날 종가가 level 이상인 날."""
    v = vix.dropna()
    return v.index[(v >= level) & (v.shift(1) < level)]


def ladder_sells(vix: pd.Series, start=SELL_START, step=SELL_STEP) -> pd.Series:
    """단계 매도 신호. VIX 가 15 이하에서 15·14·13… 단계에 처음 닿는 날마다 1회.
    하루에 여러 단계를 내려가면 그 수만큼. 15를 넘으면 초기화.
    반환: 날짜 → 그날 매도 횟수."""
    out, low = {}, None
    for d, v in vix.dropna().items():
        if v > start:
            low = None
            continue
        lvl = start - step * int((start - v) // step)   # 닿은 가장 낮은 단계
        k = (start - lvl) // step + 1 if low is None else max(0, (low - lvl) // step)
        if k:
            out[d] = int(k)
        low = lvl if low is None else min(low, lvl)
    return pd.Series(out, dtype=int)


def ath_sells(close: pd.Series, vix: pd.Series, buy_dates, start) -> pd.Series:
    """신고가 매도 신호 (종목별, 달러 종가 기준). 공탐 판과 같고 '공탐 60 초과' 대신 'VIX 15 이하'.
    반환: 날짜 → 그날 매도 비율."""
    bd = pd.DatetimeIndex(buy_dates)
    bd = bd[bd >= start]
    prior_max = close.cummax().shift(1)
    vx = vix.reindex(close.index)
    out, armed, phase, prev = {}, False, False, None
    for d, c in close.items():
        if d >= start and ((bd <= d) & ((bd > prev) if prev is not None else True)).any():
            armed, phase = True, False
        prev = d
        if d < start:
            continue
        if phase:
            v = vx.get(d)
            if pd.notna(v):
                if v <= ATH_EXIT:
                    out[d] = ATH_DAILY
                else:
                    phase = False
        elif armed and pd.notna(prior_max.get(d)) and c >= prior_max[d]:
            out[d], armed, phase = ATH_FIRST, False, True
    return pd.Series(out, dtype=float)


def build(ctx) -> list[Strategy]:
    vix = ctx.prices("^VIX")["Close"]
    tickers = TICKERS
    start = pd.Timestamp("2020-01-01")  # 분석 시작일 (공탐 전략과 같게)
    ind = Indicator("VIX", vix, VIX_BANDS)
    sells = ladder_sells(vix)
    out = []
    for lv in BUY_LEVELS:
        out += _build_level(ctx, vix, lv, tickers, start, ind, sells)
    return out


def _build_level(ctx, vix, lv, tickers, start, ind, sells) -> list[Strategy]:
    buys = cross_up(vix, lv)
    ath = {t: ath_sells(ctx.prices(t)["Close"], vix, buys, start) for t in tickers if t != TOP1}
    buy_cond = ("조건", f"VIX 종가가 {lv} 아래에 있다가 {lv} 이상으로 올라선 날 (전날 {lv} 미만 → 그날 {lv} 이상)")

    out = []
    c = CURRENCY["USD"]
    for vk, short, kind in [("-sell5", f"VIX {lv} 돌파 매수 + 단계 매도 5%", "ladder"),
                            ("-ath", f"VIX {lv} 돌파 매수 + 신고가 매도", "ath")]:
        tab = f"vix-cross{lv}{vk}"
        if kind == "ath":
            title = f"VIX가 {lv}을 넘는 날마다 {c['each']}씩 매수, 신고가에서 50% + VIX 15 이하 구간 매일 2% 매도: TQQQ·QLD·SOXL·QQQ·시총 1위"
            summary = (f"VIX가 {lv} 아래에서 {lv} 이상으로 올라선 날마다 {c['each']}씩 사고, 그 뒤 주가가 상장 이후 최고 종가에 다시 닿으면 "
                       "보유 수량의 50%를 팝니다. 이어서 VIX가 15 이하인 날마다 2%씩 팔고, 15를 넘으면 멈춥니다. 판 돈은 다음 매수에 먼저 씁니다.")
            rules = [buy_cond,
                     ("매수", f"신호마다 해당 종목 {c['each']}. 현금이 있으면 먼저 쓰고 모자라는 만큼만 새로 넣음"),
                     ("매도 1", "VIX 매수 뒤, 종가가 상장 이후 최고 종가에 다시 닿은 날 보유 수량의 50%"),
                     ("매도 2", "그다음 날부터 VIX가 15 이하인 날마다 보유 수량의 2%. 15를 넘으면 멈춤"),
                     ("반복", f"멈춘 뒤 다음 VIX {lv} 돌파 매수가 있어야 다시 신고가 50% 매도가 가능")]
        else:
            title = f"VIX가 {lv}을 넘는 날마다 {c['each']}씩 매수, VIX 15 이하 구간에서 5%씩 단계 매도: TQQQ·QLD·SOXL·QQQ·시총 1위"
            summary = (f"VIX가 {lv} 아래에서 {lv} 이상으로 올라선 날마다 {c['each']}씩 사고, VIX가 15·14·13…에 처음 내려설 때마다 "
                       "보유 수량의 5%씩 팝니다. 판 돈은 현금으로 두었다가 다음 매수에 먼저 씁니다.")
            rules = [buy_cond,
                     ("매수", f"신호마다 해당 종목 {c['each']}. 현금이 있으면 먼저 쓰고 모자라는 만큼만 새로 넣음"),
                     ("매도", "VIX 15 이하에서 15·14·13…(1 간격) 단계에 처음 닿는 날마다 그날 보유 수량의 5%. "
                             "하루에 두 단계를 내려가면 두 번. 15를 넘으면 단계 초기화")]
        rules += [("체결", "신호일(장 마감 후 확정) 다음 거래일 시가에 매수·매도"),
                  ("현금", "판 돈은 이자 없이 계좌에 두고 평가액에 포함. 투자금은 밖에서 새로 넣은 돈만 셈"),
                  ("기타", "소수점 매매 허용, 수수료·세금 미반영"),
                  ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)")]
        if kind == "ath":
            sells_for = lambda close: ath_sells(close, vix, buys, start)
        else:
            sells_for = lambda close: 1 - (1 - 0.05) ** sells
        top1 = top1_kwargs(ctx, start, sells_for)
        for t in tickers:
            out.append(Strategy(
                id=f"{tab}-{t}", tab=tab, group="VIX", short=short, title=title, summary=summary,
                rules=rules + [TOP1_RULE] + c["rules"] + TAIL_RULES, tickers=[t], amount=c["amount"], start=start,
                signal_dates=buys, indicator=ind, indicator_key="vix", currency="USD",
                sell_fracs=None if t == TOP1 else (ath[t] if kind == "ath" else 1 - (1 - 0.05) ** sells),
                **(top1 if t == TOP1 else {})))
    return out
