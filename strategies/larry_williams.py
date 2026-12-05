"""래리 윌리엄스 단기 매매 규칙 백테스트 (2026-12-06 사용자 지정).

notes/larry-williams.md 6장 "백테스트할 수 있는 규칙"에서 사용자가 고른 것:
- 단기 패턴: 변동성 돌파(k=0.5, 다음 날 시가 청산), 우프스(당일 종가 청산), 스매시 데이(베일아웃 = 첫 수익 시가 청산)
- 달력 효과: 요일 효과(월~금 5개 모두), 월말·월초(월말 4거래일 + 월초 3거래일 보유)
- %R(10) 과매도 반전: −80 아래에서 위로 올라오면 매수, −20 위로 가면 매도
종목: SPY·SSO·UPRO·QQQ·QLD·TQQQ, 2020-01-01부터, $10,000 전액 회전(복리), 거래당 0.05%.
계산은 bt/trade_engine.py (계좌 전액을 사고파는 엔진).
"""
from __future__ import annotations

import pandas as pd

TICKERS = ["SPY", "SSO", "UPRO", "QQQ", "QLD", "TQQQ"]
START = pd.Timestamp("2020-01-01")
K = 0.5
WR_N, WR_LOW, WR_HIGH = 10, -80, -20
TOM_BEFORE, TOM_AFTER = 4, 3  # 월말 4거래일 + 월초 3거래일
DAYS = ["월", "화", "수", "목", "금"]

COMMON = [
    ("자금", "$10,000로 시작해 거래마다 계좌 전액으로 사고 전액을 팜 (복리). 종목마다 따로 계산"),
    ("비용", "사고팔 때마다 거래 금액의 0.05% (수수료 + 슬리피지)"),
    ("비교", "같은 종목을 첫 거래일 시가에 전액 사서 끝까지 보유 (매수 보유)"),
    ("기간", "2020-01-01부터 최신 거래일까지"),
    ("주가", "야후 파이낸스 수정주가 (분할·배당 반영), 일봉"),
]


def _bars(px):
    d = px.index
    return d, px["Open"].to_numpy(), px["High"].to_numpy(), px["Low"].to_numpy(), px["Close"].to_numpy()


def _tr(d, i, ip, at_in, j, jp, at_out):
    return {"entry_date": d[i], "entry_px": float(ip), "entry_at": at_in,
            "exit_date": d[j], "exit_px": float(jp), "exit_at": at_out}


def vol_breakout(px):
    """오늘 고가 ≥ 시가 + k×전날 범위면 그 가격(시가 + k×범위)에 매수, 다음 날 시가에 매도."""
    d, o, h, l, c = _bars(px)
    out = []
    for i in range(1, len(d) - 1):
        if d[i] < START:
            continue
        lv = o[i] + K * (h[i - 1] - l[i - 1])
        if h[i] >= lv:
            out.append(_tr(d, i, lv, "intraday", i + 1, o[i + 1], "open"))
    return out


def oops(px):
    """시가가 전날 저가 아래로 갭 하락 출발, 장중 고가가 전날 저가에 닿으면 전날 저가에 매수, 당일 종가에 매도."""
    d, o, h, l, c = _bars(px)
    return [_tr(d, i, l[i - 1], "intraday", i, c[i], "close")
            for i in range(1, len(d)) if d[i] >= START and o[i] < l[i - 1] <= h[i]]


def smash(px):
    """종가 < 전날 저가인 날(스매시 데이) 다음 날, 그 고가를 넘으면 매수(시가가 이미 위면 시가).
    매도: 산 다음 날부터 시가가 매수가보다 높은 첫날 시가 (베일아웃). 들고 있는 동안 새 신호는 무시."""
    d, o, h, l, c = _bars(px)
    out, i = [], 1
    while i < len(d) - 2:
        if d[i] >= START and c[i] < l[i - 1] and h[i + 1] > h[i]:
            e = i + 1
            ep = max(o[e], h[i])
            j = e + 1
            while j < len(d) and o[j] <= ep:
                j += 1
            if j >= len(d):  # 아직 못 빠져나옴: 마지막 종가로 평가만 (청산 표시)
                out.append(_tr(d, e, ep, "open" if o[e] > h[i] else "intraday", len(d) - 1, c[-1], "open_position"))
                break
            out.append(_tr(d, e, ep, "open" if o[e] > h[i] else "intraday", j, o[j], "open"))
            i = j  # 판 날 종가로 새 스매시 데이가 될 수 있음
            continue
        i += 1
    return out


def weekday(px, wd):
    """요일 wd(0=월)마다 시가에 사서 그날 종가에 매도."""
    d, o, h, l, c = _bars(px)
    return [_tr(d, i, o[i], "open", i, c[i], "close") for i in range(len(d)) if d[i] >= START and d[i].weekday() == wd]


def turn_of_month(px):
    """매달 끝에서 5번째 거래일 종가에 사서(월말 4거래일 보유) 다음 달 3번째 거래일 종가에 매도."""
    d, o, h, l, c = _bars(px)
    s = pd.Series(range(len(d)), index=d)
    groups = [g.to_numpy() for _, g in s.groupby(d.to_period("M"))]
    out = []
    for a, b in zip(groups, groups[1:]):
        if len(a) <= TOM_BEFORE or len(b) < TOM_AFTER:
            continue
        i, j = a[-TOM_BEFORE - 1], b[TOM_AFTER - 1]
        if d[i] < START:
            continue
        out.append(_tr(d, i, c[i], "close", j, c[j], "close"))
    return out


def williams_r(px, n=WR_N):
    hh = px["High"].rolling(n).max()
    ll = px["Low"].rolling(n).min()
    return (hh - px["Close"]) / (hh - ll) * -100


def wr_reversal(px):
    """%R(10)이 −80 아래에 있다가 −80 위로 올라온 날 신호 → 다음 날 시가 매수.
    들고 있다가 %R이 −20 위로 간 날 신호 → 다음 날 시가 매도."""
    d, o, h, l, c = _bars(px)
    r = williams_r(px).to_numpy()
    out, held = [], None
    for i in range(1, len(d) - 1):
        if held is None:
            if d[i] >= START and r[i - 1] < WR_LOW <= r[i]:
                held = i + 1
        elif r[i] > WR_HIGH and i + 1 > held:
            out.append(_tr(d, held, o[held], "open", i + 1, o[i + 1], "open"))
            held = None
    if held is not None:
        out.append(_tr(d, held, o[held], "open", len(d) - 1, c[-1], "open_position"))
    return out


# (id, 짧은 이름, 제목, 설명, 규칙, 거래 함수)
def strategies():
    out = [
        ("lw-volbreak", "변동성 돌파",
         "래리 윌리엄스 변동성 돌파 (k=0.5)",
         "오늘 가격이 시가에서 전날 하루 움직임(고가−저가)의 절반 이상 오르면 그 가격에 사고, 다음 날 시가에 팝니다.",
         [("매수", "오늘 고가 ≥ 오늘 시가 + 0.5 × (전날 고가 − 전날 저가)이면 그 기준가에 매수"),
          ("매도", "다음 거래일 시가"),
          ("한계", "일봉만 써서 장중 순서를 모름. 기준가에 닿았다고 보고 그 값에 체결")],
         vol_breakout),
        ("lw-oops", "우프스",
         "래리 윌리엄스 우프스 (갭 하락 되돌림)",
         "전날 저가보다 낮게 출발했다가 장중에 전날 저가까지 되돌아오면 그 값에 사서 그날 종가에 팝니다.",
         [("매수", "오늘 시가 < 전날 저가이고, 오늘 고가 ≥ 전날 저가이면 전날 저가에 매수"),
          ("매도", "당일 종가"),
          ("손절", "없음 (당일 종가에 무조건 청산)")],
         oops),
        ("lw-smash", "스매시 데이",
         "래리 윌리엄스 스매시 데이 (베일아웃 청산)",
         "종가가 전날 저가 아래로 떨어진 날(스매시 데이) 다음 날, 그 고가를 넘으면 삽니다. 시가가 산 값보다 높게 출발하는 첫날 시가에 팝니다.",
         [("스매시 데이", "종가 < 전날 저가인 날"),
          ("매수", "다음 날 고가가 스매시 데이 고가를 넘으면 그 고가에 매수 (시가가 이미 위면 시가)"),
          ("매도", "산 다음 날부터, 시가가 매수가보다 높은 첫날 시가 (베일아웃)"),
          ("손절", "없음 (책은 스매시 데이 저가 손절을 함께 쓰지만, 사용자 선택에 따라 베일아웃만 적용)"),
          ("필터", "추세 필터 없음")],
         smash),
        ("lw-tom", "월말·월초",
         "래리 윌리엄스 월말·월초 (TDOM)",
         "매달 마지막 4거래일과 다음 달 첫 3거래일만 들고 있습니다.",
         [("매수", "매달 끝에서 5번째 거래일 종가 (월말 4거래일을 보유)"),
          ("매도", "다음 달 3번째 거래일 종가")],
         turn_of_month),
        ("lw-wr", "%R 반전",
         "래리 윌리엄스 %R(10) 과매도 반전",
         "Williams %R(10)이 −80 아래(과매도)에 있다가 위로 올라오면 사고, −20 위(과매수)로 가면 팝니다.",
         [("지표", "%R = (10일 최고가 − 오늘 종가) ÷ (10일 최고가 − 10일 최저가) × (−100)"),
          ("매수", "전날 %R < −80, 오늘 %R ≥ −80인 날 신호 → 다음 거래일 시가"),
          ("매도", "들고 있는 동안 %R > −20인 날 신호 → 다음 거래일 시가")],
         wr_reversal),
    ]
    for wd, name in enumerate(DAYS):
        out.append((f"lw-dow{wd + 1}", f"요일: {name}",
                    f"래리 윌리엄스 요일 효과: {name}요일",
                    f"매주 {name}요일 시가에 사서 그날 종가에 팝니다. 다섯 요일을 모두 계산해 나란히 봅니다.",
                    [("매수", f"{name}요일 시가 (그날 휴장이면 그 주는 건너뜀)"), ("매도", "같은 날 종가")],
                    lambda px, wd=wd: weekday(px, wd)))
    return out


def run_all(ctx) -> list[dict]:
    from bt.trade_engine import summarize
    pxs = {t: ctx.prices(t) for t in TICKERS}
    res = []
    for sid, short, title, summary, rules, fn in strategies():
        for t in TICKERS:
            r = summarize(pxs[t], fn(pxs[t]), START)
            res.append({"id": sid, "short": short, "title": title, "summary": summary,
                        "rules": rules + COMMON, "ticker": t, **r})
    return res
