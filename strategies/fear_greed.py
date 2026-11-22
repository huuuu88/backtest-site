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

BASE_RULES = [
    ("체결", "신호일(장 마감 후 지수 확정) 다음 거래일 시가에 매수"),
    ("보유", "매도 없이 끝까지 보유, 소수점 매수 허용, 수수료·세금 미반영"),
    ("주가", "야후 파이낸스 수정주가 (분할·배당 반영)"),
]
TAIL_RULES = [
    ("기간", "2020-01-01부터 최신 거래일까지"),
    ("지수", "CNN Fear & Greed (2021-01까지 아카이브, 이후 CNN 공식 등급) — whit3rabbit/fear-greed-data"),
]
CURRENCY = {  # 통화별: 1회 매수 금액, 표기, 환율 규칙
    "KRW": dict(amount=10_000_000, each="1,000만 원", total="3,000만 원", tag="원화",
                rules=[("환율", "매수·평가 모두 그날 원/달러 환율(야후 파이낸스 KRW=X 종가)로 환산, 환전 수수료 미반영")]),
    "USD": dict(amount=10_000, each="$10,000", total="$30,000", tag="달러",
                rules=[("환율", "달러로 계산, 환율 미반영")]),
}


def build(ctx) -> list[Strategy]:
    fg: pd.DataFrame = ctx.fear_greed
    tickers = ["TQQQ", "QLD", "SOXL"]
    start = pd.Timestamp("2020-01-01")  # 분석 시작일 (사용자 지정)
    ind = Indicator("CNN 공포탐욕지수", fg["score"], FG_BANDS)

    ef = fg["rating"].eq("extreme fear")
    every_day = fg.index[ef]
    entry_day = fg.index[ef & ~ef.shift(1, fill_value=False)]

    out = []
    conds = [
        ("daily", "매일 매수", every_day, "Extreme Fear인 날마다",
         "공포탐욕지수 등급이 Extreme Fear인 모든 거래일에",
         ("조건", "CNN 공포탐욕지수 등급 = Extreme Fear (지수 25 미만)인 모든 날")),
        ("entry", "첫날만 매수", entry_day, "Extreme Fear 진입일에만",
         "공포탐욕지수가 Extreme Fear로 새로 들어선 첫날에만",
         ("조건", "전날은 Extreme Fear가 아니고 당일 Extreme Fear가 된 날 (연속 구간의 첫날)")),
    ]
    for cur, c in CURRENCY.items():
        sfx = "" if cur == "KRW" else "-usd"
        for key, short, dates, head, when, cond in conds:
            tab = f"fg-extreme-fear-{key}{sfx}"
            for t in tickers:  # 종목마다 독립된 계좌: 같은 신호, 같은 금액으로 그 종목만 산다
                out.append(Strategy(
                    id=f"{tab}-{t}", tab=tab, group="공포탐욕지수", short=f"{short} ({c['tag']})",
                    title=f"{head} {c['each']}씩 매수: TQQQ vs QLD vs SOXL ({c['tag']} 기준)",
                    summary=f"{when} 한 종목에 {c['each']}씩 사서 보유했을 때, 종목별로 따로 계산해 비교합니다.",
                    rules=[cond, ("매수", f"신호마다 해당 종목 {c['each']} (TQQQ·QLD·SOXL 각각 별도 계좌로 계산)")]
                          + BASE_RULES + c["rules"] + TAIL_RULES,
                    tickers=[t], amount=c["amount"], start=start, signal_dates=dates, indicator=ind,
                    indicator_key="fear_greed", currency=cur))
    return out
