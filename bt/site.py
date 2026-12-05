"""GitHub Pages 로 올릴 정적 사이트를 docs/ 에 만든다.

dashboard/ 에 만든 페이지(index.html)와 데이터(data/*.json)를 그대로 쓰고,
claude.ai 대시보드가 주던 기능(dash: 데이터 불러오기·그리기·색)은 web/site_shell.html 이 대신한다.
notes/*.md (트레이더 조사 자료 등)는 "자료" 탭과 홈 칸으로 넣는다.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
SRC = ROOT / "dashboard"
NOTES = ROOT / "notes"
OUT = ROOT / "docs"


def _note(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^# (.+)$", text, re.M)
    title = m.group(1).strip() if m else path.stem
    if m:  # 제목은 접고 펴는 줄에 쓰므로 본문에서는 뺀다
        text = text[:m.start()] + text[m.end():]
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    body = body.replace("<table>", '<div class="docwrap"><table>').replace("</table>", "</table></div>")
    body = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', body)
    return {"id": path.stem, "title": title, "html": body}


def _library(page: str) -> str:
    notes = [_note(p) for p in sorted(NOTES.glob("*.md"))] if NOTES.exists() else []
    if not notes:
        return page
    e = html.escape
    nav = '    <button type="button" role="tab" data-tab="library" aria-selected="false">자료</button>\n  </nav>'
    cards = "\n".join(
        f'        <button type="button" class="card homecard" data-go="library">\n'
        f'          <span class="ttl">{e(n["title"])}</span>\n'
        f'          <span class="lab">조사·정리한 자료</span>\n'
        f'          <span class="go">눌러서 보기 →</span>\n        </button>' for n in notes)
    home = ('    <section id="home-lib" class="stack-md">\n      <h2>자료</h2>\n'
            '      <p class="muted">트레이더와 기법을 조사해 정리한 글입니다.</p>\n'
            f'      <div class="homegrid">\n{cards}\n      </div>\n    </section>\n  </section>\n\n  <section id="overview"')
    arts = "\n".join(
        f'    <details class="doc" id="note-{e(n["id"])}"{" open" if i == 0 else ""}>\n'
        f'      <summary>{e(n["title"])}</summary>\n      <div class="docbody">\n{n["html"]}\n      </div>\n    </details>'
        for i, n in enumerate(notes))
    section = ('  <!-- 자료: notes/*.md 를 빌드 때 HTML 로 바꿔 넣는다 -->\n'
               '  <section id="library" class="tab" role="tabpanel" hidden>\n'
               '    <div class="stack-sm"><h2>자료</h2><p class="muted">제목을 누르면 펼치거나 접습니다.</p></div>\n'
               f'{arts}\n  </section>\n\n  <details id="notes">')
    for old, new in (("  </nav>", nav), ('  </section>\n\n  <section id="overview"', home), ('  <details id="notes">', section)):
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


def write_site(built_at: str) -> Path:
    ids = sorted(p.stem for p in (SRC / "data").glob("*.json"))
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data").mkdir(parents=True)
    for i in ids:  # 페이지에는 rows 만 필요 (meta 의 계산 코드는 빼서 용량을 줄인다)
        rows = json.loads((SRC / "data" / f"{i}.json").read_text(encoding="utf-8"))["rows"]
        (OUT / "data" / f"{i}.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
    page = _library((SRC / "index.html").read_text(encoding="utf-8"))
    shell = (WEB / "site_shell.html").read_text(encoding="utf-8")
    html_out = (shell.replace("{{DATASETS}}", json.dumps(ids))
                .replace("{{BUILT_AT}}", built_at)
                .replace("{{PAGE}}", page.rstrip("\n")))
    (OUT / "index.html").write_text(html_out, encoding="utf-8")
    shutil.copy(WEB / "vendor" / "d3.min.js", OUT / "d3.min.js")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages 가 파일을 가공하지 않게
    return OUT
