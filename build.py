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
from bt.site import write_site
from strategies import larry_williams
import pandas as pd

from bt.engine import TOP1, run
from stats.market import INDICES, analyze as market_stats
from stats.top_cap import COMPANIES, analyze as top_cap_stats, confirmed_leader, daily_caps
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
    "top_events": "미국 시가총액 1위 교체(20거래일 연속 유지로 확정, 1996~). date = 처음 1위에 오른 날, confirm_date = 20거래일째. "
                  "<역할>_<기간>_pct 는 주가 수익률(%, 배당 미포함), _ex_pp 는 같은 기간 S&P 500 대비 초과(%p). post* 는 date, conf* 는 confirm_date 기준.",
    "top_summary": "역할(새 1위 / 밀려난 1위) × 기간별 평균. ex_* 는 S&P 500 대비 초과(%p), beat_pct 는 S&P 500보다 더 오른 교체의 비율.",
    "top_path": "교체일 종가 = 100 으로 놓은 거래일별 평균 주가(level)와 S&P 500 대비(rel, 주가÷지수×100), -63 ~ +252 거래일.",
    "top_now": "가장 최근 거래일의 1위와 그 연속 일수. pending=true 면 아직 20거래일을 못 채워 교체로 확정되지 않은 상태.",
    "top_caps": "1위를 해 본 회사들의 주간 시가총액(십억 달러). companiesmarketcap.com 기록을 종가로 이어 붙인 일별 값의 주말 값.",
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

    @cached_property
    def company_closes(self):
        return {t: data.load_close(t, self.update) for t in COMPANIES}

    @cached_property
    def company_mcaps(self):
        return {t: data.load_marketcap(slug, self.update) for t, (_, slug) in COMPANIES.items()}

    @cached_property
    def top1_leader(self):
        """날짜 → 그날 확정된 시총 1위 티커 (시총 1위 교체 탭과 같은 기준)."""
        return confirmed_leader(daily_caps(self.company_closes, self.company_mcaps))

    def top1_universe(self, start):
        """start 이후(직전 며칠 포함) 1위였던 티커들 = 시총 1위 계좌가 살 수 있는 종목."""
        ld = self.top1_leader
        return sorted(set(ld[ld.index >= start - pd.Timedelta(days=10)].unique()))

    def prices_for(self, s):
        if TOP1 in s.tickers:
            return {u: self.prices(u) for u in self.top1_universe(s.start)}
        return {t: self.prices_in(t, s.currency) for t in s.tickers}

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
            res = run(s, ctx.prices_for(s))
            strategies.append(s)
            results.append(res)
            k = res["kpi"]
            print(f"[{s.id}] 매수 {k['n_buys']}건, 투자 {k['invested']:,.0f} → {k['value']:,.0f} {s.currency} ({k['ret']:+.1%})")

    mk = market_stats({t: ctx.prices(t) for t in INDICES})
    mk.pop("monthly")  # 월별 원자료는 페이지에 쓰지 않음 (요약만 올림)
    tc = top_cap_stats(ctx.company_closes, ctx.company_mcaps, ctx.prices("^GSPC")["Close"])
    mk.update(tc)
    market = {k: (v, MARKET_NOTES[k]) for k, v in mk.items()}
    built_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lw = larry_williams.run_all(ctx)
    for r in lw:
        if r["ticker"] == "TQQQ":
            print(f"[{r['id']}] TQQQ 거래 {r['n_trades']}번, $10,000 → ${r['final']:,.0f} (보유 ${r['bh_final']:,.0f})")
    out = write_dashboard(strategies, results, ctx, built_at=built_at, market=market, lw=lw)
    site = write_site(built_at)
    print(f"완료: {out}, 사이트: {site}")


if __name__ == "__main__":
    main()
