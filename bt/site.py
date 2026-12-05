"""GitHub Pages 로 올릴 정적 사이트를 docs/ 에 만든다.

dashboard/ 에 만든 페이지(index.html)와 데이터(data/*.json)를 그대로 쓰고,
claude.ai 대시보드가 주던 기능(dash: 데이터 불러오기·그리기·색)은 web/site_shell.html 이 대신한다.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
SRC = ROOT / "dashboard"
OUT = ROOT / "docs"


def write_site(built_at: str) -> Path:
    ids = sorted(p.stem for p in (SRC / "data").glob("*.json"))
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data").mkdir(parents=True)
    for i in ids:  # 페이지에는 rows 만 필요 (meta 의 계산 코드는 빼서 용량을 줄인다)
        rows = json.loads((SRC / "data" / f"{i}.json").read_text(encoding="utf-8"))["rows"]
        (OUT / "data" / f"{i}.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
    page = (SRC / "index.html").read_text(encoding="utf-8")
    shell = (WEB / "site_shell.html").read_text(encoding="utf-8")
    html = (shell.replace("{{DATASETS}}", json.dumps(ids))
            .replace("{{BUILT_AT}}", built_at)
            .replace("{{PAGE}}", page.rstrip("\n")))
    (OUT / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(WEB / "vendor" / "d3.min.js", OUT / "d3.min.js")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages 가 파일을 가공하지 않게
    return OUT
