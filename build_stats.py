"""시장 통계 대시보드 파일을 만든다 (나스닥 100·S&P 500 홀짝 해, 월별, 선거).

    python build_stats.py            # 지수 데이터 갱신 후 빌드
    python build_stats.py --offline  # 캐시된 데이터로만 빌드

만들어지는 것: dashboard_stats/data/*.json ({rows, meta}), dashboard_stats/store/index.json (페이지 문서)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from bt import data
from stats.market import INDICES, analyze

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dashboard_stats"
NOTES = {
    "annual": "지수별 연 수익률(%), 전년 마지막 종가 대비 그해 마지막 종가. partial=true 는 진행 중인 해.",
    "parity": "홀수·짝수 해와 대통령 임기 4년 주기별 연 수익률 요약. p_value 는 순열검정(2만 번) 양측 p값.",
    "month_summary": "달마다 월 수익률 요약(1985-11~끝난 마지막 달). diff_pp 는 전체 월평균 대비 차이, p_value 는 그달 vs 나머지 달.",
    "season": "계절(석 달의 월 수익률)과 반년(해마다 5~10월, 11~4월 6개월 누적) 요약. p_value 는 여름 vs 겨울, 5~10월 vs 11~4월.",
    "elections": "선거마다 선거 전 3개월, 후 3·6·12개월 지수 수익률(%). 선거일 종가 기준.",
    "election_summary": "선거 종류·기간별 평균. base_* 는 아무 주나 기준으로 잡은 같은 길이 수익률(평소).",
    "election_path": "선거일 종가 = 100 으로 놓은 거래일별 평균 지수 (-63 ~ +252 거래일, 1년 뒤까지 데이터가 있는 선거만).",
}


def page() -> str:
    base = (ROOT / "web" / "dashboard.html").read_text(encoding="utf-8")
    style = base[base.index("<style>"): base.index("</style>") + len("</style>")]
    style = style.replace("</style>", ".bx h3.sub { font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); font-weight: var(--cds-font-weight-medium); }\n"
                                      ".bx .cards.four { grid-template-columns: repeat(2, minmax(0, 1fr)); }\n"
                                      "@media (min-width: 760px) { .bx .cards.four { grid-template-columns: repeat(4, minmax(0, 1fr)); } }\n"
                                      ".bx .tname { display: flex; align-items: center; gap: 6px; font-size: var(--cds-font-size-caption); font-weight: var(--cds-font-weight-medium); }\n</style>")
    i = base.index("<script>\n/* 공통 도구")
    lib = base[i: base.index("</script>", i) + len("</script>")]
    body = (ROOT / "web_stats" / "body.html").read_text(encoding="utf-8")
    return '<meta name="dash-one-writer">\n' + style + "\n\n" + lib + "\n\n" + body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    res = analyze({t: data.load_prices(t, not a.offline) for t in INDICES})
    res.pop("monthly")  # 월별 원자료는 페이지에 쓰지 않음 (요약만 올림)
    built = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    code = [{"label": f, "value": (ROOT / f).read_text(encoding="utf-8"), "type": "code", "lang": "python"}
            for f in ["stats/market.py", "bt/data.py", "build_stats.py"]]
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "store").mkdir(parents=True, exist_ok=True)
    for name, rows in res.items():
        payload = {"rows": rows, "meta": [{"label": "설명", "value": NOTES[name]}] + code + [{"label": "생성 시각", "value": built}]}
        (OUT / "data" / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    html = page()
    (OUT / "index.html").write_text(html, encoding="utf-8")
    (OUT / "store" / "index.json").write_text(json.dumps({"text": html}, ensure_ascii=False), encoding="utf-8")
    print({k: len(v) for k, v in res.items()}, "→", OUT)


if __name__ == "__main__":
    main()
