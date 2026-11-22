"""백테스트 결과 → claude.ai 대시보드 파일.

데이터 파일 (dashboard/data/*.json, 형식 {rows, meta}):
  strategies  전략별 요약 1행
  tickers     전략×종목 요약
  yearly      전략×연도
  equity      전략×주(週) 누적 투자금·평가액 (매주 마지막 거래일 + 마지막 날)
  trades      전략×신호일 매수 내역 (종목별 체결가는 px_<티커> 열)
  fear_greed  공포탐욕지수 일별
퍼센트 값은 % 단위(31.4 = 31.4%), 금액은 strategies.currency 통화(현재 원화).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dashboard"
WEB = ROOT / "web"
CODE_FILES = ["bt/engine.py", "bt/data.py", "bt/dashboard.py"]


def _pct(v):
    return None if v is None else round(float(v) * 100, 2)


def _meta(extra_files: list[str], note: str) -> list[dict]:
    meta = [{"label": "설명", "value": note}]
    for f in CODE_FILES + extra_files:
        meta.append({"label": f, "value": (ROOT / f).read_text(encoding="utf-8"), "type": "code", "lang": "python"})
    return meta


def _weekly_index(dates: list[str]) -> list[int]:
    s = pd.Series(range(len(dates)), index=pd.to_datetime(dates))
    idx = s.groupby(s.index.to_period("W-FRI")).last().tolist()
    if idx[-1] != len(dates) - 1:
        idx.append(len(dates) - 1)
    return idx


def build_rows(results: list[dict], ctx) -> dict[str, list[dict]]:
    strategies, tickers, yearly, equity, trades = [], [], [], [], []
    for r in results:
        k, sid = r["kpi"], r["id"]
        gap = None if k["xirr"] is None or k["dca_xirr"] is None else (k["xirr"] - k["dca_xirr"]) * 100
        strategies.append({
            "id": sid, "title": r["title"], "short": r["short"], "group": r["group"], "currency": r["currency"],
            "start": r["period"]["start"], "end": r["period"]["end"],
            "n_signals": k["n_signals"], "n_buys": k["n_buys"],
            "invested": round(k["invested"]), "value": round(k["value"]), "profit": round(k["profit"]),
            "ret_pct": _pct(k["ret"]), "mult": round(k["value"] / k["invested"], 2) if k["invested"] else None,
            "xirr_pct": _pct(k["xirr"]),
            "dca_value": round(k["dca_value"]) if k["dca_value"] is not None else None,
            "dca_ret_pct": _pct(k["dca_ret"]), "dca_xirr_pct": _pct(k["dca_xirr"]),
            "xirr_diff_pp": None if gap is None else round(gap, 2),
            "xirr_gap_pp": None if gap is None else round(abs(gap), 2),
            "worst_pct": _pct(k["worst_ret"]), "worst_date": k["worst_date"],
            "mdd_pct": _pct(k["mdd"]), "mdd_peak": k["mdd_peak"], "mdd_trough": k["mdd_trough"],
            "mdd_recovered": k["mdd_recovered"] or "아직 회복 못 함",
            "dca_mdd_pct": _pct(k["dca_mdd"]),
            "mdd_diff_pp": None if k["mdd"] is None or k["dca_mdd"] is None else round((k["mdd"] - k["dca_mdd"]) * 100, 2),
            "pending": ", ".join(r["pending"]) if r["pending"] else "없음",
        })
        for p in r["per_ticker"]:
            tickers.append({
                "strategy": sid, "ticker": p["ticker"], "n_buys": p["n_buys"],
                "invested": round(p["invested"]), "shares": round(p["shares"], 2),
                "avg_cost": None if p["avg_cost"] is None else round(p["avg_cost"], 2),
                "last_price": round(p["last_price"], 2), "value": round(p["value"]),
                "ret_pct": _pct(p["ret"]), "xirr_pct": _pct(p["xirr"]),
                "worst_pct": _pct(p["worst_ret"]), "worst_date": p["worst_date"],
                "mdd_pct": _pct(p["mdd"]), "dca_mdd_pct": _pct(p["dca_mdd"]),
                "dca_ret_pct": _pct(p["dca_ret"]), "dca_xirr_pct": _pct(p["dca_xirr"]),
            })
        S = r["series"]
        dates = S["dates"]
        ye = pd.Series(range(len(dates)), index=pd.to_datetime(dates)).groupby(lambda d: d.year).last()
        ymap = {y["year"]: y for y in r["yearly"]}
        for year, i in ye.items():
            y = ymap[year]
            di, dv = S["dca_invested"][i], S["dca_value"][i]
            yearly.append({
                "strategy": sid, "year": int(year), "n_signals": y["n_signals"],
                "invested_year": round(y["invested_year"]), "invested_cum": round(y["invested_cum"]),
                "value_end": round(y["value_end"]), "ret_pct": _pct(y["ret_cum"]),
                "dca_ret_pct": _pct(dv / di - 1) if di else None,
            })
        wk = pd.Series(range(len(dates)), index=pd.to_datetime(dates)).groupby(pd.to_datetime(dates).to_period("W-FRI"))
        wmin = lambda arr, ii: min((arr[j] for j in ii if arr[j] is not None), default=None)
        for _, grp in wk:
            ii = list(grp.values)
            i = ii[-1]
            inv, val, di, dv = S["invested"][i], S["value"][i], S["dca_invested"][i], S["dca_value"][i]
            dd, ddd = wmin(S["dd"], ii), wmin(S["dca_dd"], ii)
            equity.append({
                "strategy": sid, "date": dates[i], "invested": round(inv), "value": round(val),
                "mult": round(val / inv, 4) if inv else None,
                "dca_invested": round(di), "dca_value": round(dv),
                "dca_mult": round(dv / di, 4) if di else None,
                "dd_pct": _pct(dd), "dca_dd_pct": _pct(ddd),
            })
        by_sig: dict[str, dict] = {}
        for t in r["trades"]:
            row = by_sig.setdefault(t["signal_date"], {
                "strategy": sid, "signal_date": t["signal_date"], "exec_date": t["exec_date"],
                "indicator": t["indicator"], "total": 0})
            row[f"px_{t['ticker']}"] = round(t["price"], 2)
            row["total"] += t["amount"]
        trades += sorted(by_sig.values(), key=lambda x: x["signal_date"])

    fg = ctx.fear_greed.reset_index()
    fear_greed = [{"date": d.strftime("%Y-%m-%d"), "score": round(float(s), 2), "rating": str(rt)}
                  for d, s, rt in zip(fg["date"], fg["score"], fg["rating"])]
    return {"strategies": strategies, "tickers": tickers, "yearly": yearly, "equity": equity,
            "trades": trades, "fear_greed": fear_greed}


NOTES = {
    "strategies": "전략별 요약. 수익률·XIRR 은 % 단위. 비교 기준은 같은 총액을 매월 첫 거래일 시가에 나눠 산 경우.",
    "tickers": "전략·종목별 요약.",
    "yearly": "전략·연도별 신호 일수, 투자금, 연말 평가액과 누적 수익률.",
    "equity": "전략별 누적 투자금과 평가액(매주 마지막 거래일), 수익률 지수의 고점 대비 하락폭(dd_pct, 그 주의 최저값).",
    "trades": "신호일별 매수 내역. 신호 다음 거래일 시가에 체결. px_<티커> 는 원화로 환산한 체결가.",
    "fear_greed": "CNN 공포탐욕지수 일별 값. whit3rabbit/fear-greed-data 의 fear-greed.csv + CNN 최신값 보충.",
}


def render_page(strategies, results) -> str:
    page = (WEB / "dashboard.html").read_text(encoding="utf-8")
    section = (WEB / "dashboard_section.html").read_text(encoding="utf-8")
    fg_block = (WEB / "dashboard_fg.html").read_text(encoding="utf-8")
    e = html.escape
    tabs, sections = [], []
    for s, r in zip(strategies, results):
        tabs.append(f'<button type="button" role="tab" data-tab="{e(s.id)}" aria-selected="false">{e(r["short"])}</button>')
        rules = "\n".join(f"<li><b>{e(k)}</b> {e(v)}</li>" for k, v in s.rules)
        th_px = "".join(f'<th data-field="px_{e(t)}">{e(t)} 체결가(원)</th>' for t in s.tickers)
        sections.append(section
                        .replace("{{SID}}", e(s.id)).replace("{{TITLE}}", e(s.title))
                        .replace("{{SUMMARY}}", e(s.summary)).replace("{{RULES}}", rules)
                        .replace("{{TH_PX}}", th_px)
                        .replace("{{FG}}", fg_block if s.indicator_key == "fear_greed" else "")
                        .replace("{{SID}}", e(s.id)))  # FG 블록 안의 {{SID}} 도 채움
    return page.replace("{{TABS}}", "\n    ".join(tabs)).replace("{{SECTIONS}}", "\n".join(sections))


def write_dashboard(strategies, results, ctx, built_at: str) -> Path:
    rows = build_rows(results, ctx)
    extra =[f"strategies/{p.name}" for p in (ROOT / "strategies").glob("*.py") if p.name != "__init__.py"]
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    for name, rr in rows.items():
        payload = {"rows": rr, "meta": _meta(extra, NOTES[name]) + [{"label": "생성 시각", "value": built_at}]}
        (OUT / "data" / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False),
                                                    encoding="utf-8")
    (OUT / "index.html").write_text(render_page(strategies, results), encoding="utf-8")
    return OUT
