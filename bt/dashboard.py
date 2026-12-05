"""백테스트 결과 → claude.ai 대시보드 파일.

전략 1개 = 종목 1개짜리 독립 계좌. 같은 탭(tab)의 전략들은 같은 신호·같은 금액으로
종목만 다르게 산 것이라 나란히 비교한다.

데이터 파일 (dashboard/data/*.json, 형식 {rows, meta}):
  strategies  전략(=탭×종목)별 요약 1행
  yearly      탭×연도, 종목별 연말 누적 수익률은 ret_<티커> 열
  equity      전략×주(週) 누적 투자금·평가액·배수·고점 대비 하락폭
  trades      탭×신호일 매수 내역, 종목별 체결가는 px_<티커> 열
  fear_greed  공포탐욕지수 일별
퍼센트 값은 % 단위(31.4 = 31.4%), 금액은 strategies.currency 통화.
"""
from __future__ import annotations

import html
import json
from collections import OrderedDict
from pathlib import Path

import pandas as pd

from stats.top_cap import COMPANIES

# 화면에 보이는 종목 이름 (시총 1위 계좌는 코드 TOP1)
LABEL = {"TOP1": "시총 1위"}
lab = lambda t: LABEL.get(t, t)
cname = lambda t: COMPANIES[t][0] if t in COMPANIES else t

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


def _tabs(strategies, results):
    """탭 id → [(strategy, result), ...] (등록 순서 유지)."""
    tabs: OrderedDict[str, list] = OrderedDict()
    for s, r in zip(strategies, results):
        tabs.setdefault(r["tab"], []).append((s, r))
    return tabs


def build_rows(strategies, results, ctx) -> dict[str, list[dict]]:
    rows_s, yearly, equity, trades, tabs_rows = [], [], [], [], []
    for tab, items in _tabs(strategies, results).items():
        s0, r0 = items[0]
        codes = [r["per_ticker"][0]["ticker"] for _, r in items]
        tabs_rows.append({
            "tab": tab, "short": r0["short"], "group": s0.group, "title": s0.title, "summary": s0.summary,
            "rules": [{"k": k, "v": v} for k, v in s0.rules],
            "tickers": [lab(t) for t in codes], "first_id": f"{tab}-{codes[0]}",
            "has_sell": s0.sell_fracs is not None, "has_top1": "TOP1" in codes,
            "indicator_key": s0.indicator_key, "currency": r0["currency"],
        })
        for s, r in items:
            k, sid, p = r["kpi"], r["id"], r["per_ticker"][0]
            tl = lab(p["ticker"])
            gap = None if k["xirr"] is None or k["dca_xirr"] is None else (k["xirr"] - k["dca_xirr"]) * 100
            rows_s.append({
                "id": sid, "tab": tab, "tab_short": r["short"], "ticker": tl, "currency": r["currency"],
                "start": r["period"]["start"], "end": r["period"]["end"],
                "n_signals": k["n_signals"], "n_buys": k["n_buys"],
                "invested": round(k["invested"]), "value": round(k["value"]), "profit": round(k["profit"]),
                "ret_pct": _pct(k["ret"]), "mult": round(k["value"] / k["invested"], 2) if k["invested"] else None,
                "xirr_pct": _pct(k["xirr"]),
                "dca_value": round(k["dca_value"]) if k["dca_value"] is not None else None,
                "dca_ret_pct": _pct(k["dca_ret"]), "dca_xirr_pct": _pct(k["dca_xirr"]),
                "xirr_diff_pp": None if gap is None else round(gap, 2),
                "worst_pct": _pct(k["worst_ret"]), "worst_date": k["worst_date"],
                "cagr_pct": _pct(k["cagr"]),
                "calmar": None if k["calmar"] is None else round(k["calmar"], 2),
                "mdd_pct": _pct(k["mdd"]), "mdd_peak": k["mdd_peak"], "mdd_trough": k["mdd_trough"],
                "mdd_recovered": k["mdd_recovered"] or "아직 회복 못 함",
                "dca_mdd_pct": _pct(k["dca_mdd"]),
                "shares": round(p["shares"], 4),
                "n_sells": p.get("n_sells", 0), "cash": round(p.get("cash", 0.0)), "sold_total": round(p.get("sold_total", 0.0)),
                "avg_cost": None if p["avg_cost"] is None else round(p["avg_cost"], 2),
                "last_price": None if p["last_price"] is None else round(p["last_price"], 2),
                "holdings": ", ".join(f"{cname(h['stock'])} ${h['value']:,.0f}" for h in p.get("holdings", [])) or None,
                "pending": ", ".join(r["pending"]) if r["pending"] else "없음",
            })
            S = r["series"]
            dates = pd.to_datetime(S["dates"])
            wk = pd.Series(range(len(dates)), index=dates).groupby(dates.to_period("W-FRI"))
            wmin = lambda arr, ii: min((arr[j] for j in ii if arr[j] is not None), default=None)
            for _, grp in wk:
                ii = list(grp.values)
                i = ii[-1]
                inv, val, di, dv = S["invested"][i], S["value"][i], S["dca_invested"][i], S["dca_value"][i]
                equity.append({
                    "strategy": sid, "tab": tab, "ticker": tl, "date": S["dates"][i],
                    "invested": round(inv), "value": round(val),
                    "mult": round(val / inv, 4) if inv else None,
                    "dca_mult": round(dv / di, 4) if di else None,
                    "dd_pct": _pct(wmin(S["dd"], ii)), "dca_dd_pct": _pct(wmin(S["dca_dd"], ii)),
                })

        # 연도별 (탭 단위, 종목은 열로)
        by_year: OrderedDict[int, dict] = OrderedDict()
        for s, r in items:
            t = lab(r["per_ticker"][0]["ticker"])
            for y in r["yearly"]:
                row = by_year.setdefault(y["year"], {
                    "tab": tab, "year": y["year"], "n_signals": y["n_signals"],
                    "invested_year": round(y["invested_year"]), "invested_cum": round(y["invested_cum"])})
                row[f"yr_{t}"] = _pct(y["ret_year"])
                row[f"inv_{t}"] = round(y["invested_cum"])
                row[f"ret_{t}"] = _pct(y["ret_cum"])
                row[f"value_{t}"] = round(y["value_end"])
        yearly += list(by_year.values())

        # 매매 내역 (탭 단위, 종목별 체결가·매도액은 열로)
        by_sig: dict[str, dict] = {}
        for s, r in items:
            for t in r["trades"]:
                row = by_sig.setdefault(t["signal_date"], {
                    "tab": tab, "signal_date": t["signal_date"], "side": "매수", "exec_date": t["exec_date"],
                    "indicator": t["indicator"], "amount": t["amount"]})
                row[f"px_{lab(t['ticker'])}"] = round(t["price"], 2)
                if t["ticker"] == "TOP1":
                    row["top1_stock"] = cname(t["stock"])
            for t in r.get("sells", []):
                row = by_sig.setdefault(t["signal_date"], {
                    "tab": tab, "signal_date": t["signal_date"], "side": f"매도 {t['frac'] * 100:.4g}%",
                    "exec_date": t["exec_date"], "indicator": t["indicator"], "amount": None})
                tl = lab(t["ticker"])
                if t["ticker"] == "TOP1":  # 시총 1위 계좌는 하루에 여러 종목을 팔 수 있다: 매도액은 합치고 종목 이름을 잇는다
                    row[f"sold_{tl}"] = row.get(f"sold_{tl}", 0) + round(t["amount"])
                    names = [x for x in (row.get("top1_stock") or "").split(", ") if x]
                    row["top1_stock"] = ", ".join(dict.fromkeys(names + [cname(t["stock"])]))
                    if len(names) == 0:
                        row[f"px_{tl}"] = round(t["price"], 2)
                    else:
                        row.pop(f"px_{tl}", None)  # 여러 종목이면 체결가 하나로 못 적음
                else:
                    row[f"px_{tl}"] = round(t["price"], 2)
                    row[f"sold_{tl}"] = round(t["amount"])
        trades += sorted(by_sig.values(), key=lambda x: x["signal_date"])

    fg = ctx.fear_greed.reset_index()
    fear_greed = [{"date": d.strftime("%Y-%m-%d"), "score": round(float(s), 2), "rating": str(rt)}
                  for d, s, rt in zip(fg["date"], fg["score"], fg["rating"])]
    return {"tabs": tabs_rows, "strategies": rows_s, "yearly": yearly, "equity": equity, "trades": trades,
            "fear_greed": fear_greed}


NOTES = {
    "tabs": "전략 탭마다 1행: 제목, 설명, 매수·매도 규칙(rules), 비교한 종목(tickers, 화면 이름), 매도 여부, 지표 이름. "
            "페이지의 전략 탭은 틀 하나에 이 값으로 그린다.",
    "strategies": "전략(탭×종목)별 요약. 종목마다 독립 계좌. 수익률·XIRR·CAGR·MDD 는 % 단위. CAGR·MDD 는 수익률 지수 기준, "
                  "calmar = CAGR / |MDD|. "
                  "비교 기준(dca_)은 같은 총액을 매월 첫 거래일 시가에 나눠 산 경우.",
    "yearly": "탭·연도별 신호 일수, 종목 1개당 투자금, 종목별 그해 수익률(yr_<티커>, 1/1~12/31 수익률 지수 기준, 첫 해는 첫 매수일부터), 연말 누적 수익률(ret_<티커>)과 평가액(value_<티커>).",
    "equity": "전략별 누적 투자금·평가액·배수(매주 마지막 거래일), 수익률 지수의 고점 대비 하락폭(그 주의 최저값).",
    "trades": "탭별 신호일 매매 내역(side: 매수/매도). 신호 다음 거래일 시가에 체결. amount 는 종목 1개당 매수 금액, "
              "px_<티커> 는 체결가, sold_<티커> 는 매도로 받은 돈(전략 통화).",
    "fear_greed": "CNN 공포탐욕지수 일별 값. whit3rabbit/fear-greed-data 의 fear-greed.csv + CNN 최신값 보충.",
}



def render_page(strategies, results) -> str:
    page = (WEB / "dashboard.html").read_text(encoding="utf-8")
    section = (WEB / "dashboard_section.html").read_text(encoding="utf-8")
    e = html.escape
    tabs_html, home = [], []
    for tab, items in _tabs(strategies, results).items():
        _, r0 = items[0]
        tabs_html.append(f'<button type="button" role="tab" data-tab="{e(tab)}" aria-selected="false">{e(r0["short"])}</button>')
        home.append(f'        <button type="button" class="card homecard" data-go="{e(tab)}">\n'
                    f'          <span class="ttl">{e(r0["short"])}</span>\n'
                    f'          <span class="lab">종목별 연환산 수익률 · MDD</span>\n'
                    f'          <span class="rows" data-draw="home-st" data-tab="{e(tab)}" data-source="strategies"></span>\n'
                    f'          <span class="go">눌러서 보기 →</span>\n        </button>')
    return (page.replace("{{TABS}}", "\n    ".join(tabs_html)).replace("{{SECTIONS}}", section.rstrip("\n"))
            .replace("{{HOME_CARDS}}", "\n".join(home))
            .replace("{{STATS_SECTIONS}}", (WEB / "stats_sections.html").read_text(encoding="utf-8").rstrip("\n") + "\n\n"
                     + (WEB / "topcap_sections.html").read_text(encoding="utf-8").rstrip("\n"))
            .replace("{{STATS_SCRIPT}}", (WEB / "stats_script.html").read_text(encoding="utf-8").rstrip("\n")))


def _code_meta(files: list[str]) -> list[dict]:
    return [{"label": f, "value": (ROOT / f).read_text(encoding="utf-8"), "type": "code", "lang": "python"} for f in files]


def write_dashboard(strategies, results, ctx, built_at: str, market: dict | None = None, lw: list | None = None) -> Path:
    """market: 시장 통계 데이터셋 {이름: (rows, 설명)} (stats/market.py, 홀짝 해·월별·선거 탭).
    lw: 래리 윌리엄스 전액 회전 결과 (strategies/larry_williams.run_all) → lw_* 데이터와 탭."""
    from bt import lw_dashboard
    rows = build_rows(strategies, results, ctx)
    if lw:
        market = dict(market or {})
        market.update({k: (v, lw_dashboard.NOTES[k]) for k, v in lw_dashboard.build_rows(lw).items()})
    extra = [f"strategies/{p.name}" for p in (ROOT / "strategies").glob("*.py") if p.name != "__init__.py"]
    metas = {name: _meta(extra, NOTES[name]) for name in rows}
    for name, (rr, note) in (market or {}).items():
        rows[name] = rr
        src = (["strategies/larry_williams.py", "bt/trade_engine.py"] if name.startswith("lw_")
               else ["stats/top_cap.py" if name.startswith("top_") else "stats/market.py"])
        metas[name] = [{"label": "설명", "value": note}] + _code_meta(src + ["bt/data.py", "build.py"])
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    for old in (OUT / "data").glob("*.json"):
        if old.stem not in rows:
            old.unlink()
    for name, rr in rows.items():
        payload = {"rows": rr, "meta": metas[name] + [{"label": "생성 시각", "value": built_at}]}
        (OUT / "data" / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False),
                                                    encoding="utf-8")
    page = render_page(strategies, results)
    if lw:
        page = lw_dashboard.add_to_page(page, lw)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    return OUT
