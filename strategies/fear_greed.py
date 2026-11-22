"""공포탐욕지수 기반 전략."""
from __future__ import annotations

import pandas as pd

from bt.engine import Indicator, Strategy

FG_BANDS = [  # CNN 등급 구간 (차트 음영용)
    {"from": 0, "to": 25, "label": "Extreme Fear"},
    {"from": 25, "to": 45, "label": "Fear"},
    {"from": 55, "to": 75, "label": "Greed"},
    {"from": 75, "to": 100, "label": "Extreme Greed"},
]

COMMON_RULES = [
    ("체결", "신호일(장 마감 후 지수 확정) 다음 거래일 시가에 매수"),
    ("보유", "매도 없이 끝까지 보유, 소수점 매수 허용, 수수료·세금 미반영"),
    ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)"),
    ("환율", "매수·평가 모두 그날 원/달러 환율(야후 파이낸스 KRW=X 종가)로 환산, 환전 수수료 미반영"),
    ("기간", "2020-01-01부터 최신 거래일까지"),
    ("지수", "CNN Fear & Greed (2021-01까지 아카이브, 이후 CNN 공식 등급) — whit3rabbit/fear-greed-data"),
]


def build(ctx) -> list[Strategy]:
    fg: pd.DataFrame = ctx.fear_greed
    tickers = ["TQQQ", "QLD", "SOXL"]
    amount = 10_000_000  # 원
    start = pd.Timestamp("2020-01-01")  # 분석 시작일 (사용자 지정)
    ind = Indicator("CNN 공포탐욕지수", fg["score"], FG_BANDS)

    ef = fg["rating"].eq("extreme fear")
    every_day = fg.index[ef]
    entry_day = fg.index[ef & ~ef.shift(1, fill_value=False)]

    base = dict(group="공포탐욕지수", tickers=tickers, amount=amount, start=start, indicator=ind,
                indicator_key="fear_greed", currency="KRW")
    return [
        Strategy(
            id="fg-extreme-fear-daily", short="Extreme Fear 매일 매수",
            title="Extreme Fear인 날마다 TQQQ·QLD·SOXL 각 1,000만 원 매수",
            summary="공포탐욕지수 등급이 Extreme Fear인 모든 거래일에 세 종목을 각각 1,000만 원씩 사서 보유",
            rules=[("조건", "CNN 공포탐욕지수 등급 = Extreme Fear (지수 25 미만)인 모든 날"),
                   ("매수", "TQQQ, QLD, SOXL 각 1,000만 원 (신호 1회당 총 3,000만 원)")] + COMMON_RULES,
            signal_dates=every_day, **base),
        Strategy(
            id="fg-extreme-fear-entry", short="Extreme Fear 첫날만 매수",
            title="Extreme Fear 진입일에만 TQQQ·QLD·SOXL 각 1,000만 원 매수",
            summary="공포탐욕지수가 Extreme Fear로 새로 들어선 첫날에만 세 종목을 각각 1,000만 원씩 사서 보유",
            rules=[("조건", "전날은 Extreme Fear가 아니고 당일 Extreme Fear가 된 날 (연속 구간의 첫날)"),
                   ("매수", "TQQQ, QLD, SOXL 각 1,000만 원 (신호 1회당 총 3,000만 원)")] + COMMON_RULES,
            signal_dates=entry_day, **base),
    ]
