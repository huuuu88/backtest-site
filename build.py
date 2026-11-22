"""모든 전략을 백테스트하고 정적 사이트(site/)를 생성한다.

    python build.py            # 데이터 갱신 후 빌드
    python build.py --offline  # 캐시된 데이터로만 빌드
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
from functools import cached_property
from pathlib import Path

import pandas as pd

from bt import data
from bt.engine import run
from strategies import MODULES

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
WEB = ROOT / "web"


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


def _page(template: str, title: str, payload: dict, depth: int) -> str:
    js = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (template.replace("{{TITLE}}", title)
            .replace("{{BASE}}", "../" * depth)
            .replace("{{DATA}}", js))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    ctx = Context(update=not args.offline)

    results = []
    for mod in MODULES:
        for s in mod.build(ctx):
            prices = {t: ctx.prices(t) for t in s.tickers}
            res = run(s, prices)
            results.append(res)
            k = res["kpi"]
            print(f"[{s.id}] 매수 {k['n_buys']}건, 투자 ${k['invested']:,.0f} → ${k['value']:,.0f} "
                  f"({k['ret']:+.1%})")

    built_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    fg = ctx.fear_greed
    meta = {"built_at": built_at,
            "fg_last": fg.index[-1].strftime("%Y-%m-%d"),
            "fg_first": fg.index[0].strftime("%Y-%m-%d")}
    gap = fg.index.to_series().diff().dt.days
    meta["fg_gaps"] = [f"{(d - pd.Timedelta(days=int(v))).strftime('%Y-%m-%d')} ~ {d.strftime('%Y-%m-%d')}"
                       for d, v in gap[gap > 5].items()]  # 주말·연휴보다 긴 지수 공백

    (SITE / "s").mkdir(parents=True, exist_ok=True)
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    for f in ["style.css", "app.js"]:
        shutil.copy(WEB / f, SITE / "assets" / f)
    import plotly
    shutil.copy(Path(plotly.__file__).parent / "package_data" / "plotly.min.js", SITE / "assets" / "plotly.min.js")

    tpl_strategy = (WEB / "strategy.html").read_text(encoding="utf-8")
    tpl_index = (WEB / "index.html").read_text(encoding="utf-8")
    keep = set()
    for r in results:
        name = f"{r['id']}.html"
        keep.add(name)
        (SITE / "s" / name).write_text(_page(tpl_strategy, r["title"], {**r, "meta": meta}, 1), encoding="utf-8")
    for old in (SITE / "s").glob("*.html"):  # 삭제된 전략 페이지 정리
        if old.name not in keep:
            old.unlink()

    index = {"meta": meta, "strategies": [
        {k: r[k] for k in ["id", "group", "title", "summary", "tickers", "amount", "period", "kpi"]} for r in results]}
    (SITE / "index.html").write_text(_page(tpl_index, "백테스트 모음", index, 0), encoding="utf-8")
    print(f"완료: {SITE / 'index.html'}")


if __name__ == "__main__":
    main()
