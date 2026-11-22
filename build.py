"""모든 전략을 백테스트하고 claude.ai 대시보드에 올릴 파일을 dashboard/ 에 만든다.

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
from strategies import MODULES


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
        px = self.prices(ticker)
        return data.to_krw(px, self.prices("KRW=X")) if currency == "KRW" else px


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

    out = write_dashboard(strategies, results, ctx, built_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    print(f"완료: {out}")


if __name__ == "__main__":
    main()
