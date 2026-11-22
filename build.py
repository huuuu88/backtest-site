"""모든 전략을 백테스트하고 시장 통계(나스닥 100·S&P 500 홀짝 해, 월별, 선거)를 계산해 claude.ai 대시보드에 올릴 파일을 dashboard/ 에 만든다.

    python build.py            # 데이터 갱신 후 빌드
    python build.py --offline  # 캐시된 데이터로만 빌드

만들어지는 것
- dashboard/data/*.json : 대시보드 데이터 파일 ({rows, meta}, meta 에 계산 코드 포함)
- dashboard/index.html  : 대시보드 페이지
- dashboard/store/*.json: 대시보드 저장소에 쓸 문서 (페이지, 데이터 설명)
"""
from __future__ import annotations

import argparse
import datetime as dt
from functools import cached_property

from bt import data
from bt.dashboard import write_dashboard
from bt.engine import run
from stats.market import INDICES, analyze as market_stats
from strategies import MODULES

# 시장 통계 데이터셋 설명 (홀수·짝수 해, 월별 수익률, 선거 전후 탭)
MARKET_NOTES = {
    "annual": "지수별 연 수익률(%), 전년 마지막 종가 대비 그해 마지막 종가. partial=true 는 진행 중인 해.",
    "parity": "홀수·짝수 해와 대통령 임기 4년 주기별 연 수익률 요약. p_value 는 순열검정(2만 번) 양측 p값.",
    "month_summary": "달마다 월 수익률 요약(1985-11~끝난 마지막 달). diff_pp 는 전체 월평균 대비 차이, p_value 는 그달 vs 나머지 달.",
    "season": "계절(석 달의 월 수익률)과 반년(해마다 5~10월, 11~4월 6개월 누적) 요약. p_value 는 여름 vs 겨울, 5~10월 vs 11~4월.",
    "elections": "선거마다 선거 전 3개월, 후 3·6·12개월 지수 수익률(%). 선거일 종가 기준.",
    "election_summary": "선거 종류·기간별 평균. base_* 는 아무 주나 기준으로 잡은 같은 길이 수익률(평소).",
    "election_path": "선거일 종가 = 100 으로 놓은 거래일별 평균 지수 (-63 ~ +252 거래일, 1년 뒤까지 데이터가 있는 선거만).",
}


class Context:
    def __init__(self, update: bool):
        self.update = update
        self._prices = {}

    @cached_property
    def fear_greed(self):
        return data.load_fear_greed(self.update)

    def prices(self, ticker):
        if ticker not in self._prices:
            self._prices[ticker] = data.load_prices(ticker, self.update)
        return self._prices[ticker]

    def prices_in(self, ticker, currency):
        return self.prices(ticker)  # 달러로만 계산 (원화 환산 버전은 2026-11-22 삭제)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    ctx = Context(update=not args.offline)

    strategies, results = [], []
    for mod in MODULES:
        for s in mod.build(ctx):
            res = run(s, {t: ctx.prices_in(t, s.currency) for t in s.tickers})
            strategies.append(s)
            results.append(res)
            k = res["kpi"]
            print(f"[{s.id}] 매수 {k['n_buys']}건, 투자 {k['invested']:,.0f} → {k['value']:,.0f} {s.currency} ({k['ret']:+.1%})")

    mk = market_stats({t: ctx.prices(t) for t in INDICES})
    mk.pop("monthly")  # 월별 원자료는 페이지에 쓰지 않음 (요약만 올림)
    market = {k: (v, MARKET_NOTES[k]) for k, v in mk.items()}
    out = write_dashboard(strategies, results, ctx, built_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), market=market)
    print(f"완료: {out}")


if __name__ == "__main__":
    main()
