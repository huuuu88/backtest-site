"""공포탐욕지수 기반 전략."""
from __future__ import annotations

import pandas as pd

from bt.engine import TOP1, Indicator, Strategy

FG_BANDS = [  # CNN 등급 구간 (차트 음영용)
    {"from": 0, "to": 25, "label": "Extreme Fear"},
    {"from": 25, "to": 45, "label": "Fear"},
    {"from": 55, "to": 75, "label": "Greed"},
    {"from": 75, "to": 100, "label": "Extreme Greed"},
]

BASE_RULES = [
    ("체결", "신호일(장 마감 후 지수 확정) 다음 거래일 시가에 매수"),
    ("보유", "매도 없이 끝까지 보유, 소수점 매수 허용, 수수료·세금 미반영"),
    ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)"),
]
TAIL_RULES = [
    ("기간", "2020-01-01부터 최신 거래일까지"),
    ("지수", "CNN Fear & Greed (2021-01까지 아카이브, 이후 CNN 공식 등급) — whit3rabbit/fear-greed-data"),
]
# 비교 종목 (2026-12-06 사용자 지정: QQQ 와 '매수일의 확정 시총 1위' 추가)
TICKERS = ["TQQQ", "QLD", "SOXL", "QQQ", TOP1]
TOP1_RULE = ("시총 1위", "매수 신호일 장 마감 기준으로 확정된 미국 시가총액 1위 주식을 삽니다(새 1위는 20거래일 연속 지킨 날부터 1위로 침). "
                         "1위가 바뀌어도 이전 1위 주식은 팔지 않고 그대로 보유하며, 매도 규칙은 보유 종목마다 따로 적용합니다"
                         "(신고가 매도는 그 종목의 신고가 기준). 2020년 이후 1위: 애플·마이크로소프트·엔비디아")


def top1_kwargs(ctx, start, sells_for) -> dict:
    """시총 1위 계좌에 넘길 값. sells_for(종가) → 매도 비율 시리즈 (None 이면 매도 없음)."""
    leader = ctx.top1_leader
    univ = ctx.top1_universe(start)
    sell_by = None if sells_for is None else {u: sells_for(ctx.prices(u)["Close"]) for u in univ}
    return {"leader": leader, "sell_by": sell_by}


# 2026-11-22 사용자 결정: 모든 계산은 달러로만 한다 (원화·환율 반영 버전은 삭제).
CURRENCY = {"USD": dict(amount=10_000, each="$10,000", rules=[("통화", "달러로 계산")])}


SELL_START, SELL_STEP = 60, 5  # 단계 매도: 60, 65, 70 ... 에 처음 닿을 때마다 한 번씩


def ladder_sells(score: pd.Series, start=SELL_START, step=SELL_STEP) -> pd.Series:
    """단계 매도 신호. 지수가 60 이상에서 60·65·70·… 단계에 처음 닿는 날마다 1회.
    하루에 여러 단계를 넘으면 넘은 단계 수만큼. 60 아래로 내려가면 단계를 초기화한다.
    반환: 날짜 → 그날 매도 횟수 (0인 날은 빠짐)."""
    out, top = {}, None
    for d, v in score.dropna().items():
        if v < start:
            top = None
            continue
        lvl = start + step * int((v - start) // step)
        k = (lvl - start) // step + 1 if top is None else max(0, (lvl - top) // step)
        if k:
            out[d] = int(k)
        top = lvl if top is None else max(top, lvl)
    return pd.Series(out, dtype=int)


ATH_FIRST, ATH_DAILY, ATH_EXIT = 0.50, 0.02, 60


def ath_sells(close: pd.Series, score: pd.Series, ef_dates, start) -> pd.Series:
    """신고가 매도 신호 (종목별, 달러 종가 기준).
    - Extreme Fear 매수 신호가 나면 '장전'된다.
    - 장전 상태에서 종가가 상장 이후 최고 종가(그 전날까지)에 다시 닿으면 그날 보유 수량의 50% 매도.
    - 다음 날부터 공포탐욕지수가 60 초과인 날마다 보유 수량의 2% 매도. 60 이하가 되면 끝.
    - 끝난 뒤에는 다음 Extreme Fear 매수가 있어야 다시 장전된다.
    반환: 날짜 → 그날 매도 비율."""
    ef = pd.DatetimeIndex(ef_dates)
    ef = ef[ef >= start]
    prior_max = close.cummax().shift(1)
    sc = score.reindex(close.index)  # 지수가 없는 날(데이터 공백)은 아무것도 하지 않음
    out, armed, phase, prev = {}, False, False, None
    for d, c in close.items():
        if d >= start and ((ef <= d) & ((ef > prev) if prev is not None else True)).any():
            armed, phase = True, False
        prev = d
        if d < start:
            continue
        if phase:
            v = sc.get(d)
            if pd.notna(v):
                if v > ATH_EXIT:
                    out[d] = ATH_DAILY
                else:
                    phase = False
        elif armed and pd.notna(prior_max.get(d)) and c >= prior_max[d]:
            out[d], armed, phase = ATH_FIRST, False, True
    return pd.Series(out, dtype=float)


# 제외한 전략 (2026-11-22, 사용자 결정): "단계 매도 10%" — 5%보다 세 종목 모두 성과가 낮아 뺐다.
# 제외한 전략 (2026-11-22, 사용자 결정): "Extreme Fear 첫날만 매수" — 매일 매수보다 성과가 좋지 않아 뺐다.
# (2020~: TQQQ 연 +21%대·QLD +20%대·SOXL +9%대로 매일 매수보다 낮음)


def build(ctx) -> list[Strategy]:
    fg: pd.DataFrame = ctx.fear_greed
    tickers = TICKERS
    start = pd.Timestamp("2020-01-01")  # 분석 시작일 (사용자 지정)
    ind = Indicator("CNN 공포탐욕지수", fg["score"], FG_BANDS)

    every_day = fg.index[fg["rating"].eq("extreme fear")]
    sells = ladder_sells(fg["score"])
    ath = {t: ath_sells(ctx.prices(t)["Close"], fg["score"], every_day, start) for t in tickers if t != TOP1}  # 달러 주가 기준
    buy_cond = ("조건", "CNN 공포탐욕지수 등급 = Extreme Fear (지수 25 미만)인 모든 날")

    out = []
    variants = [  # (탭 접미사, 짧은 이름, 매도 비율)
        ("", "공탐지수 매일 매수", 0.0),
        ("-sell5", "공탐지수 매수 + 단계 매도 5%", 0.05),
        ("-ath", "공탐지수 매수 + 신고가 매도", "ath"),
    ]
    for cur, c in CURRENCY.items():
        for vk, short, frac in variants:
            tab = f"fg-extreme-fear-daily{vk}"
            pct = "" if frac == "ath" else f"{frac * 100:.0f}%"
            if frac == "ath":
                title = f"공탐지수가 Extreme Fear인 날마다 {c['each']}씩 매수, 신고가에서 50% + 탐욕 구간 매일 2% 매도: TQQQ·QLD·SOXL·QQQ·시총 1위"
                summary = (f"Extreme Fear인 날마다 {c['each']}씩 사고, 그 뒤 주가가 상장 이후 최고 종가에 다시 닿으면 보유 수량의 50%를 팝니다. "
                           "이어서 공포탐욕지수가 60 이하로 내려갈 때까지 매일 2%씩 팝니다. 판 돈은 다음 매수에 먼저 씁니다.")
                rules = [buy_cond,
                         ("매수", f"신호마다 해당 종목 {c['each']}. 현금이 있으면 먼저 쓰고 모자라는 만큼만 새로 넣음"),
                         ("매도 1", "Extreme Fear 매수 뒤, 종가가 상장 이후 최고 종가에 다시 닿은 날 보유 수량의 50%"),
                         ("매도 2", "그다음 날부터 공포탐욕지수가 60을 넘는 날마다 보유 수량의 2%. 60 이하가 되면 멈춤"),
                         ("반복", "멈춘 뒤 다음 Extreme Fear 매수가 있어야 다시 신고가 50% 매도가 가능"),
                         ("체결", "신호일(장 마감 후 확정) 다음 거래일 시가에 매수·매도"),
                         ("현금", "판 돈은 이자 없이 계좌에 두고 평가액에 포함. 투자금은 밖에서 새로 넣은 돈만 셈"),
                         ("기타", "소수점 매매 허용, 수수료·세금 미반영"),
                         ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)")]
            elif frac:
                title = f"공탐지수가 Extreme Fear인 날마다 {c['each']}씩 매수, 탐욕 구간에서 {pct}씩 단계 매도: TQQQ·QLD·SOXL·QQQ·시총 1위"
                summary = (f"Extreme Fear인 날마다 {c['each']}씩 사고, 공포탐욕지수가 60·65·70…에 처음 닿을 때마다 "
                           f"보유 수량의 {pct}씩 팝니다. 판 돈은 현금으로 두었다가 다음 매수에 먼저 씁니다.")
                rules = [buy_cond,
                         ("매수", f"신호마다 해당 종목 {c['each']}. 현금이 있으면 먼저 쓰고 모자라는 만큼만 새로 넣음"),
                         ("매도", f"지수 60 이상에서 60·65·70…(5 간격) 단계에 처음 닿는 날마다 그날 보유 수량의 {pct}. "
                                 "하루에 두 단계를 넘으면 두 번. 60 아래로 내려가면 단계 초기화"),
                         ("체결", "신호일(장 마감 후 지수 확정) 다음 거래일 시가에 매수·매도"),
                         ("현금", "판 돈은 이자 없이 계좌에 두고 평가액에 포함. 투자금은 밖에서 새로 넣은 돈만 셈"),
                         ("기타", "소수점 매매 허용, 수수료·세금 미반영"),
                         ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)")]
            else:
                title = f"공탐지수가 Extreme Fear인 날마다 {c['each']}씩 매수: TQQQ·QLD·SOXL·QQQ·시총 1위"
                summary = f"Extreme Fear인 날마다 한 종목에 {c['each']}씩 사서 보유했을 때, 종목별로 따로 계산해 비교합니다."
                rules = [buy_cond, ("매수", f"신호마다 해당 종목 {c['each']} (종목마다 별도 계좌로 계산)")] + BASE_RULES
            if frac == "ath":
                sells_for = lambda close: ath_sells(close, fg["score"], every_day, start)
            elif frac:
                sells_for = lambda close, f=frac: 1 - (1 - f) ** sells
            else:
                sells_for = None
            top1 = top1_kwargs(ctx, start, sells_for)
            for t in tickers:  # 종목마다 독립된 계좌: 같은 신호, 같은 금액으로 그 종목만 산다
                sf = None if t == TOP1 or not frac else (ath[t] if frac == "ath" else 1 - (1 - frac) ** sells)
                out.append(Strategy(
                    id=f"{tab}-{t}", tab=tab, group="공포탐욕지수", short=short,
                    title=title, summary=summary, rules=rules + [TOP1_RULE] + c["rules"] + TAIL_RULES,
                    tickers=[t], amount=c["amount"], start=start, signal_dates=every_day, indicator=ind,
                    indicator_key="fear_greed", currency=cur, sell_fracs=sf,
                    **(top1 if t == TOP1 else {})))
    return out
