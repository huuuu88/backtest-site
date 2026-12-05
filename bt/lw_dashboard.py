"""래리 윌리엄스 백테스트 결과 → 페이지 데이터(lw_*)와 "래리 윌리엄스" 탭.

전액 회전 엔진(bt/trade_engine.py) 결과는 적립식 탭(#strat)과 지표가 달라서 탭을 따로 둔다.
탭 하나 안에서 규칙을 고르고(dash.params().lw), 종목을 고른다(dash.params().lwt).
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

from strategies.larry_williams import DAYS, TICKERS

WEB = Path(__file__).resolve().parent.parent / "web"
p = lambda v: None if v is None else round(float(v) * 100, 2)
d = lambda ts: ts.strftime("%Y-%m-%d")

NOTES = {
    "lw_tabs": "래리 윌리엄스 규칙마다 1행: 이름, 설명, 규칙(rules).",
    "lw_summary": "규칙×종목 요약. $10,000 전액 회전, 거래당 0.05%. 퍼센트는 % 단위. bh_ 는 같은 종목 매수 보유. "
                  "exposure_pct 는 하루라도 들고 있던 날의 비율.",
    "lw_equity": "규칙×종목 평가액(매주 마지막 거래일 종가 기준)과 고점 대비 하락폭(그 주 최저).",
    "lw_bh": "종목별 매수 보유 평가액(매주 마지막 거래일)과 고점 대비 하락폭.",
    "lw_yearly": "규칙×종목×연도 수익률(전략 ret_pct, 매수 보유 bh_pct)과 그해 거래 수.",
    "lw_trades": "규칙×종목 거래 목록. ret_pct 는 비용을 뺀 거래 수익률. open=true 면 아직 들고 있는 거래(마지막 종가로 평가).",
}


def _weekly(eq: pd.Series):
    dd = eq / eq.cummax() - 1
    g = pd.Series(range(len(eq)), index=eq.index).groupby(eq.index.to_period("W-FRI"))
    for _, ii in g:
        i = ii.values
        yield eq.index[i[-1]], float(eq.iloc[i[-1]]), float(dd.iloc[i].min())


def build_rows(res: list[dict]) -> dict[str, list[dict]]:
    tabs, summ, equity, bh, yearly, trades = [], [], [], [], [], []
    seen_bh = set()
    for r in res:
        sid, t = r["id"], r["ticker"]
        if not tabs or tabs[-1]["id"] != sid:
            tabs.append({"id": sid, "short": r["short"], "title": r["title"], "summary": r["summary"],
                         "rules": [{"k": k, "v": v} for k, v in r["rules"]], "start": r["start"], "end": r["end"]})
        summ.append({
            "id": sid, "short": r["short"], "ticker": t, "final": round(r["final"]), "ret_pct": p(r["ret"]),
            "cagr_pct": p(r["cagr"]), "mdd_pct": p(r["mdd"]), "mdd_peak": r["mdd_peak"], "mdd_trough": r["mdd_trough"],
            "calmar": None if r["calmar"] is None else round(r["calmar"], 2),
            "n_trades": r["n_trades"], "win_pct": p(r["win_rate"]), "avg_trade_pct": None if r["avg_trade"] is None else round(r["avg_trade"] * 100, 3),
            "exposure_pct": p(r["exposure"]),
            "bh_final": round(r["bh_final"]), "bh_ret_pct": p(r["bh_ret"]), "bh_cagr_pct": p(r["bh_cagr"]),
            "bh_mdd_pct": p(r["bh_mdd"]), "bh_calmar": None if r["bh_calmar"] is None else round(r["bh_calmar"], 2),
            "cagr_diff_pp": None if r["cagr"] is None or r["bh_cagr"] is None else round((r["cagr"] - r["bh_cagr"]) * 100, 2),
        })
        for dt_, v, dd in _weekly(r["equity"]):
            equity.append({"id": sid, "ticker": t, "date": d(dt_), "value": round(v), "dd_pct": p(dd)})
        if t not in seen_bh:
            seen_bh.add(t)
            for dt_, v, dd in _weekly(r["bh"]):
                bh.append({"ticker": t, "date": d(dt_), "value": round(v), "dd_pct": p(dd)})
        for y in r["yearly"]:
            yearly.append({"id": sid, "ticker": t, "year": y["year"], "ret_pct": p(y["ret"]), "bh_pct": p(y["bh_ret"]),
                           "n_trades": y["n_trades"]})
        for x in r["trades"]:
            trades.append({"id": sid, "ticker": t, "entry_date": d(x["entry_date"]), "entry_px": round(x["entry_px"], 2),
                           "exit_date": d(x["exit_date"]), "exit_px": round(x["exit_px"], 2),
                           "ret_pct": round(x["ret"] * 100, 2), "open": x["exit_at"] == "open_position"})
    return {"lw_tabs": tabs, "lw_summary": summ, "lw_equity": equity, "lw_bh": bh, "lw_yearly": yearly, "lw_trades": trades}


def _home(res: list[dict]) -> str:
    """홈 칸: 규칙마다(요일은 하나로) 종목별 연복리 — 전략 / 매수 보유. 숫자는 빌드 때 넣는다."""
    e = html.escape
    f = lambda v: "—" if v is None else f"{v * 100:+.1f}%"
    by = {}
    for r in res:
        by.setdefault(r["id"], {})[r["ticker"]] = r
    cards = []
    for sid, rows in by.items():
        if sid.startswith("lw-dow") and sid != "lw-dow1":
            continue
        if sid == "lw-dow1":
            name, lab = "요일 효과 (월~금)", "요일별 연복리 · SPY / TQQQ"
            kv = "".join(f'<span class="kv"><span class="k">{DAYS[i]}요일</span><span>{f(by[f"lw-dow{i + 1}"]["SPY"]["cagr"])} / '
                         f'{f(by[f"lw-dow{i + 1}"]["TQQQ"]["cagr"])}</span></span>' for i in range(5))
        else:
            name, lab = next(iter(rows.values()))["short"], "연복리 · 전략 / 매수 보유"
            kv = "".join(f'<span class="kv"><span class="k">{t}</span><span>{f(rows[t]["cagr"])} / {f(rows[t]["bh_cagr"])}</span></span>'
                         for t in TICKERS)
        cards.append(f'        <button type="button" class="card homecard" data-go="lw" data-lw="{e(sid)}">\n'
                     f'          <span class="ttl">{e(name)}</span>\n          <span class="lab">{e(lab)}</span>\n'
                     f'          <span class="rows">{kv}</span>\n          <span class="go">눌러서 보기 →</span>\n        </button>')
    return ('    <section id="home-lw" class="stack-md">\n      <h2>래리 윌리엄스 단기 매매</h2>\n'
            '      <p class="muted">2020년부터 $10,000로 시작해 신호마다 계좌 전액을 사고판 결과입니다(거래당 0.05% 비용). '
            '연복리는 CAGR, 비교는 같은 종목을 그냥 들고 있었을 때입니다.</p>\n'
            '      <div class="homegrid">\n' + "\n".join(cards) + '\n      </div>\n    </section>\n')


def add_to_page(page: str, res: list[dict]) -> str:
    nav = '<button type="button" role="tab" data-tab="lw" aria-selected="false">래리 윌리엄스</button>\n    '
    inserts = [
        ('<button type="button" role="tab" data-tab="parity"', nav + '<button type="button" role="tab" data-tab="parity"'),
        ('    <section id="home-mk" class="stack-md">', _home(res) + '    <section id="home-mk" class="stack-md">'),
        ('  <details id="notes">', (WEB / "lw_sections.html").read_text(encoding="utf-8").rstrip("\n") + '\n\n  <details id="notes">'),
    ]
    for old, new in inserts:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page.rstrip("\n") + "\n\n" + (WEB / "lw_script.html").read_text(encoding="utf-8").rstrip("\n") + "\n"
