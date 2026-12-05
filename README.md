# 백테스트 사이트

조건별 백테스트 결과를 표와 그래프로 정리한 정적 사이트.

- 사이트: https://huuuu88.github.io/backtest-site/ (GitHub Pages, `master` 브랜치의 `docs/` 폴더)
- 갱신: `python build.py` 후 커밋하고 push 하면 1분 안에 반영된다.

## 사용법

```powershell
pip install -r requirements.txt
python build.py            # 데이터 갱신 + 전체 전략 재계산 + docs/ 생성
python build.py --offline  # 캐시된 데이터로만 재생성
```

## 구조

| 경로 | 역할 |
|---|---|
| `bt/data.py` | 데이터 수집·캐시 (공포탐욕지수, 야후 파이낸스 주가) |
| `bt/engine.py` | 신호 기반 정액 매수·보유 엔진, 지표(XIRR, 최악 평가수익률, 월 적립 비교) |
| `strategies/*.py` | 전략 정의. 새 모듈은 `strategies/__init__.py`의 `MODULES`에 등록 |
| `web/` | 사이트 템플릿(HTML/CSS/JS) |
| `dashboard/` | 계산 결과 (페이지 본문, 데이터 원본) |
| `docs/` | GitHub Pages 로 올라가는 사이트 (`bt/site.py`, `web/site_shell.html`) |
| `notes/` | 조사 자료(마크다운). 빌드 때 사이트의 "자료" 탭과 홈 칸으로 들어간다 |
| `data/` | 데이터 캐시 |

## 데이터

- **공포탐욕지수**: [whit3rabbit/fear-greed-data](https://github.com/whit3rabbit/fear-greed-data) `fear-greed.csv` (2011-01-03~, 평일 자동 갱신).
  이 CSV에 아직 반영되지 않은 최신일만 CNN 엔드포인트(`production.dataviz.cnn.io/index/fearandgreed/graphdata/<시작일>`)로 보충.
  원본에 2020-06-05 ~ 2020-07-09 공백이 있다.
- **주가**: yfinance 수정주가 (분할·배당 반영).

## 공통 체결 규칙

- 신호는 장 마감 후 확정된 값으로 판단 → **다음 거래일 시가**에 매수 (미래 정보 사용 방지)
- 매도 없음, 소수점 매수 허용, 수수료·세금·환율 미반영
- 비교 기준: 같은 총액을 분석 기간의 매월 첫 거래일 시가에 균등 분할 매수
