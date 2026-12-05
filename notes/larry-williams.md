# 래리 윌리엄스 (Larry R. Williams) 정리

> 2026-12-06 조사. 웹 자료(위키백과, 출판사 목차, 지표 해설, 커뮤니티 구현·재검증 글)를 모아 정리했다.
> 책 원문을 직접 확인하지는 못했다. 그래서 규칙마다 **근거 수준**을 붙였다.
>
> - **확실**: 여러 자료가 같은 내용을 말하고, 지표 정의처럼 널리 표준화된 것
> - **2차 자료**: 커뮤니티 구현·요약 글에만 근거가 있고, 세부 숫자는 구현마다 다른 것
> - **불확실**: 출처가 하나뿐이거나 서로 엇갈리는 것

---

## 1. 어떤 사람인가

| 항목 | 내용 | 근거 |
|---|---|---|
| 출생 | 1942년, 미국 몬태나 | 확실 (위키백과) |
| 직업 | 주식·선물 트레이더, 저술가. 1970~80년대 몬태나에서 선거에 출마한 정치 경력도 있음 | 확실 |
| 대표 성과 | 1987년 로빈스 월드컵 선물 트레이딩 대회 우승. 1년 동안 $10,000 → 약 $1,137,600 (+11,376%) | 우승은 확실, 수익률 숫자는 자료마다 10,900~11,376%로 엇갈림 |
| 가족 | 딸 미셸 윌리엄스(배우)가 1997년 같은 대회에서 약 1,000%로 우승 | 2차 자료 |
| 논란 | 1987년 다른 계좌들은 손실이었다는 주장, NFA 조사 이야기가 포럼에 있음 | 불확실 (포럼 글뿐, 1차 자료로 확인 못 함) |
| 지금 활동 | 해마다 시장 전망 보고서, StockCharts 연재, 자체 지표(WillVal 등) 제공 | 확실 |

### 주요 저서

| 책 | 연도 | 핵심 |
|---|---|---|
| *How I Made One Million Dollars Last Year Trading Commodities* | 1973 | 초기 선물 매매법 |
| *Sure Thing Commodity Trading* | 1970~80년대 (자료마다 다름) | 계절성(시즌) 매매를 다룬 초기 책 |
| *The Definitive Guide to Futures Trading* | 1988~89 | 선물 매매 종합 |
| *Long-Term Secrets to Short-Term Trading* | 1999, 2판 2011 | **가장 중요한 책.** 변동성 돌파, 요일·월중 날짜 패턴, 스매시 데이, 우프스, 자금 관리 |
| *The Right Stock at the Right Time* | 2003 | 언제 시장에 있을지 + 어떤 종목을 고를지 (주식 투자자용) |
| *Trade Stocks & Commodities with the Insiders: Secrets of the COT Report* | 2005 | CFTC 포지션 보고서(COT)로 큰손 따라가기 |

---

## 2. 생각의 뼈대 (철학)

1. **시장은 무작위가 아니지만 완벽하지도 않다.** 유리한 경향(요일, 월중 날짜, 계절, 패턴)이 있고, 그 경향이 겹치는 날에만 거래한다.
2. **변동성이 커지는 순간이 추세의 시작이다.** 전날 범위보다 크게 움직이기 시작하면 그 방향으로 따라간다(변동성 돌파).
3. **대중이 틀리는 지점을 노린다.** 갭으로 크게 출발했다가 되돌리는 날(우프스), 큰 손실 마감 다음 날 반전(스매시 데이)처럼 감정적 움직임이 끝나는 곳.
4. **큰손(상업적 헤저)이 무엇을 하는지 본다.** COT 보고서에서 상업 거래자가 극단적으로 매수 쪽이면 바닥 근처.
5. **가치와 함께 본다.** 주가를 채권(TLT), 금, 달러와 비교해 상대적으로 싼지 비싼지 판단한다(WillVal).
6. **손실 관리가 먼저다.** 지금 거래는 질 거라고 가정하고, 자금 관리 공식으로 크기를 정한다. 그가 말하는 실패 원인은 대부분 손실을 키운 것.
7. **단기 매매도 며칠짜리 스윙이다.** 하루 안에 끝내는 매매보다 2~5일 들고 가는 것을 선호(서평자 해석, 2차 자료).

---

## 3. 지표

### 3-1. Williams %R (확실)

- 정의: `%R = (N일 최고가 − 오늘 종가) ÷ (N일 최고가 − N일 최저가) × (−100)`
- 범위 0 ~ −100. −20 위는 과매수, −80 아래는 과매도로 흔히 읽는다. 기본 N은 14(원래 10을 썼다는 이야기도 있음).
- 스토캐스틱 %K를 위아래 뒤집은 것과 같다.

### 3-2. 얼티밋 오실레이터 (Ultimate Oscillator) (확실)

- 매수 압력 `BP = 종가 − min(오늘 저가, 전날 종가)`
- 실제 범위 `TR = max(오늘 고가, 전날 종가) − min(오늘 저가, 전날 종가)`
- `평균7 = ΣBP(7)/ΣTR(7)`, `평균14`, `평균28` 같은 식
- `UO = 100 × (4×평균7 + 2×평균14 + 평균28) ÷ 7`
- 매수 신호(원래 규칙): UO가 30 아래에서 가격과 상승 다이버전스 → 다이버전스 구간의 고점을 넘을 때. 70 위에서는 반대.
- 발표 연도는 1976 또는 1985로 자료가 엇갈림.

### 3-3. COT 지수 (확실, 세부값은 2차 자료)

- `COT 지수 = 100 × (이번 주 상업 순포지션 − 기간 최저) ÷ (기간 최고 − 기간 최저)`
- 기간은 3년(156주)이 기본으로 알려져 있고, 26주 판을 쓰기도 함.
- 80(또는 75) 이상: 상업 거래자가 강하게 매수 → 강세. 20(또는 25) 이하: 약세.
- 데이터: CFTC가 매주 화요일 기준 포지션을 금요일에 공개. 선물(지수 선물, 금, 채권, 원자재)에만 있음.

### 3-4. WillVal (가치 지수) (2차 자료)

- 종목 가격을 비교 대상(기본 TLT, 또는 금 GLD, 달러 UUP)과 비교한 상대 가치를 0~100으로 정규화.
- 75 이상 고평가, 15 이하 저평가.
- 정확한 계산식은 공개된 1차 자료로 확인하지 못했다. 트레이딩뷰에 커뮤니티 구현이 있음.

---

## 4. 매매 기법

### 4-1. 변동성 돌파 (Volatility Breakout) — 2차 자료

- 매수 기준가 = **오늘 시가 + k × 전날 범위(고가 − 저가)**. 오늘 고가가 이 값을 넘으면 그 가격에 매수.
- 매도(공매도) 기준가 = 오늘 시가 − k × 전날 범위.
- k는 보통 0.5 언저리(구현마다 다름). 범위 대신 최근 N일 평균 범위나 ATR을 쓰기도 함.
- 청산은 구현마다 다름: 당일 종가, 다음 날 시가(첫 수익 시가), 손절.
- 한국에서는 "래리 윌리엄스 변동성 돌파 전략"으로 비트코인 자동매매에 많이 알려짐(k=0.5, 다음 날 시가 청산).

### 4-2. 우프스 (Oops!) — 2차 자료

- 매수: 오늘 시가가 **전날 저가보다 낮게** 갭 하락 출발 → 가격이 다시 전날 저가까지 올라오면 그 가격에 매수.
- 매도: 시가가 전날 고가보다 높게 출발 → 전날 고가 아래로 내려오면 매도.
- 손절은 원래 규칙에 없다는 자료가 있고, 구현에서는 당일 저가를 많이 씀.
- 일봉 기준 패턴. 갭이 없으면 거래 없음.

### 4-3. 스매시 데이 (Smash Day) — 2차 자료

- 매수용 스매시 데이: 종가가 **전날(또는 최근 N일) 저가 아래**로 마감한 날. 다음 날 그 스매시 데이의 고가를 넘으면 매수.
- 손절: 스매시 데이의 저가.
- 상승 추세 속 조정이 끝날 때 가장 좋다고 함. 강한 하락 추세에 거슬러서는 쓰지 말 것.
- 변형인 숨은 스매시 데이(Hidden Smash Day)는 고가 근처에서 출발해 저가 근처에서 마감했지만 전날 저가는 안 깬 날.

### 4-4. 요일 패턴 (TDW) — 2차 자료

- 책은 S&P 지수 선물로 "요일마다 사서 하루 보유"를 비교해 **월요일이 가장 강하다**고 했고, 목요일은 약한 편이라고 함.
- 커뮤니티 재검증에서는 월요일 결과만 책과 비슷하고 나머지는 재현이 안 됐다는 지적이 있음.

### 4-5. 월중 거래일 패턴 (TDOM) — 2차 자료

- 달의 첫 거래일을 1, 마지막 거래일을 −1로 센다.
- 윌리엄스는 특정 거래일(예: 월초)에 지수가 강하다는 통계를 써서, 다른 신호와 겹치는 날만 거래하는 필터로 활용.
- 비슷한 학술·실무 현상: 월말 4일 + 월초 3일만 보유하면 매수 보유와 비슷한 수익에 낙폭은 훨씬 작다는 검증(Quantified Strategies).

### 4-6. 계절성·선거 주기 — 확실(일반 현상), 윌리엄스 전용 규칙은 불확실

- 해마다 연간 전망 보고서에서 계절성 곡선과 주기로 1년 흐름을 예측.
- 중간선거 해 하반기 바닥 → 이듬해(대선 전 해) 강세는 그가 자주 언급하는 주제. 이 사이트의 **선거 전후 탭**과 **홀수·짝수 해 탭**이 같은 현상을 지수로 확인한 것.

### 4-7. 청산 규칙 — 2차 자료

책 요약에서 말하는 세 가지:
1. 모든 거래에 금액 손절(달러 스톱)
2. **베일아웃(bailout)**: 처음으로 수익인 상태로 시작하는 날의 시가에 청산("첫 수익 시가")
3. 반대 신호가 나오면 청산 후 반대로 진입

### 4-8. 자금 관리 공식 — 2차 자료(널리 인용됨)

- **매매 수량 = (계좌 잔고 × 위험 비율) ÷ 시스템의 최대 손실(1계약 또는 1주당)**
- 평균 손실이 아니라 지금까지의 최대 손실을 기준으로 하는 것이 핵심.
- 예: 잔고 $100,000, 위험 비율 40%, 계약당 최대 손실 $5,000 → 8계약. (대회용 공격적 설정이라 일반 투자에는 위험하다는 평이 많음. 보통은 2~10%로 낮춰 씀.)

---

## 5. 어떤 시장을 거래했고, 어떻게 골랐나

### 5-1. 거래한 시장

- **나스닥 선물 위주가 아니었다.** 주력 기법이 만들어진 1970~90년대에는 나스닥 선물이 없었거나 막 생긴 때였다(나스닥 100 선물 1996년, E-mini 나스닥 1999년 상장).
- 경력 전체로 보면 원자재 선물(곡물·축산·금속·통화), 미국 국채 선물, S&P 500 지수 선물(1982년 상장), 주식을 거래했다. (2차 자료)
- 대표작 *Long-Term Secrets to Short-Term Trading*의 사례는 **S&P 500 선물과 국채 선물**이 중심이다. 요일 효과도 S&P 선물로 검증했다.
- 1987년 대회에서 정확히 어떤 상품을 거래했는지는 공개 자료로 확인하지 못했다. (불확실)

### 5-2. 선물에서 시장을 고르는 방식

"좋은 종목"을 찾는 것이 아니라, 유리한 조건이 겹친 시장만 고른다.

1. **COT:** 상업 헤저가 그 시장에서 극단적으로 매수 쪽인가
2. **계절성:** 해마다 이 시기에 오르는 경향이 있는가
3. **상대 가치:** 다른 시장과 비교해 싼가 (금은 국채 대비, 주식은 채권 대비 등)
4. **타이밍:** 위 조건이 맞은 시장에서 변동성 돌파·우프스·스매시 데이 같은 패턴이 나오면 진입

패턴은 "언제 들어갈지"를 정하는 도구이고, "무엇을 살지"는 1~3으로 거른다.

### 5-3. 주식에서 고르는 방식 (*The Right Stock at the Right Time*, 2003)

1. **먼저 시장에 있을 때인지 판단:** 10년 주기, 4년(대통령 임기) 주기, 계절성, 채권 시장으로 주식 시장 예측
2. **그 시기에 살 종목:** 할인된(저평가) 종목, 종목별 투자자 심리. 지금의 WillVal(채권·금·달러 대비 가치)이 이 흐름이다.
3. 구체적인 선별 숫자는 공개 자료로 확인하지 못했다. 책 원문 확인 필요. (불확실)

### 5-4. 백테스트에 주는 의미

- 그의 단기 패턴은 대부분 **S&P 지수로 검증**됐다. 나스닥 레버리지 ETF(TQQQ·QLD)에 쓰면 원래와 다른 시장에서 시험하는 셈이다.
- 그래서 **S&P 500 레버리지 ETF**로 시험하는 것이 원래 조건에 더 가깝다 (2026-12-06 사용자 의견).

  | 상품 | 배수 | 상장 | 비고 |
  |---|---|---|---|
  | SPY | 1배 | 1993 | 비교 기준 |
  | SSO | 2배 | 2006 | ProShares Ultra S&P500 |
  | UPRO | 3배 | 2009 | ProShares UltraPro S&P500 |
  | SPXL | 3배 | 2008 | Direxion Daily S&P 500 Bull 3X |

- 그의 방식에 맞추려면 "패턴만으로 매매"보다 **"필터(계절성·추세·가치) + 패턴 진입"** 조합도 함께 비교하는 것이 좋다.

---

## 6. 백테스트할 수 있는 규칙

이 사이트의 데이터(야후 파이낸스 일봉 시가·고가·저가·종가, 2020년~)로 바로 할 수 있는지 표시했다.

| # | 규칙 | 진입 | 청산(제안) | 데이터 | 바로 가능? | 주의할 점 |
|---|---|---|---|---|---|---|
| 1 | 변동성 돌파 | 오늘 고가 ≥ 시가 + k×전날 범위면 그 가격에 매수 | 다음 날 시가 | 일봉 | ✅ | 일봉만으로는 장중 순서를 모름. 시가가 이미 기준가 위면 시가 체결로 처리. k는 0.5로 시작 |
| 2 | 우프스 매수 | 시가 < 전날 저가, 그리고 오늘 고가 ≥ 전날 저가면 전날 저가에 매수 | 당일 종가 또는 다음 날 시가 | 일봉 | ✅ | 손절을 당일 저가로 하면 같은 날 순서 문제 생김 → 종가 청산이 깔끔 |
| 3 | 스매시 데이 매수 | 종가 < 전날 저가인 날 다음 날, 그 고가를 넘으면 매수 | 첫 수익 시가(베일아웃) 또는 N일 뒤 | 일봉 | ✅ | 추세 필터(예: 종가 > 50일 이동평균)를 넣을지 정해야 함 |
| 4 | 요일 효과 | 매주 특정 요일 시가 매수 | 그날 종가 | 일봉 | ✅ | 요일 5개를 모두 보여 주고, 사후에 좋은 요일만 고르는 함정을 피해야 함 |
| 5 | 월말·월초 (TDOM) | 월말 −4 거래일 종가 매수 | 월초 3번째 거래일 종가 | 일봉 | ✅ | 이 사이트의 "월별 수익률" 탭과 같은 지수로 비교 가능 |
| 6 | %R 과매도 반전 | %R(10 또는 14) < −80 이었다가 −80 위로 올라온 날 매수 | %R > −20 또는 N일 | 일봉 | ✅ | 기간·문턱값을 바꿔 가며 과최적화 주의 |
| 7 | 얼티밋 오실레이터 다이버전스 | UO < 30 다이버전스 후 고점 돌파 | UO > 70 등 | 일봉 | ⚠️ | 다이버전스를 기계적으로 정의하는 기준을 따로 정해야 함 |
| 8 | 베일아웃 청산 | (다른 진입 신호와 조합) | 첫 수익 시가 | 일봉 | ✅ | 청산 규칙이라 위 1~3, 6에 붙여서 비교 |
| 9 | 자금 관리 공식 | — | — | 백테스트 결과 | ✅ | 지금 사이트는 "신호마다 $10,000"이라 방식이 다름. 별도 비교용 |
| 10 | COT 지수 | 상업 COT 지수 ≥ 80 이면 매수 | ≤ 20 | CFTC 주간 데이터 | ❌ | 새 데이터 소스 필요. 주식 ETF에는 직접 적용 불가(지수 선물 포지션을 대리로 써야 함) |
| 11 | WillVal | WillVal ≤ 15 매수 | ≥ 75 | 주가 + TLT | ⚠️ | 정확한 공식이 비공개라 근사식으로만 가능 |
| 12 | 선거 주기 | 중간선거 해 9~10월 매수 | 이듬해 상반기 | 지수 | ✅(이미 통계 탭 있음) | 표본이 작음(10번) |

**공통으로 정해야 할 것** (실제로 돌릴 때 물어볼 부분)
- 대상 종목: S&P 500 레버리지(SSO 2배, UPRO·SPXL 3배)와 SPY를 기본 후보로, 지금 탭의 TQQQ·QLD·SOXL·QQQ·시총 1위도 함께 비교할지
- 한 번에 얼마: 신호마다 $10,000(지금 방식) 또는 계좌 전체 회전
- 수수료·슬리피지 반영 여부(단기 매매라 결과에 큰 영향)
- 기간: 2020년부터(지금 사이트 기준) 또는 더 길게

---

## 7. 주의

- 윌리엄스 자신의 숫자는 대부분 1980~90년대 선물 시장 기준이다. 그 뒤 많은 사람이 같은 패턴을 쓰면서 약해졌을 수 있다(특히 요일 효과).
- 커뮤니티 재검증 중에는 손절을 넣으면 오히려 성과가 나빠졌다는 결과(15개 시장)도 있다.
- 1987년 대회 수익률은 자료마다 숫자가 다르고, 실제 계좌 전체 성과에 대한 의문도 제기돼 있다.

## 출처

- [위키백과: Larry R. Williams](https://en.wikipedia.org/wiki/Larry_R._Williams)
- [Complete Traders Edge: 11,376% 기록](https://completetradersedge.com/larry-williams-11376-percent-trading-record/)
- [Quantified Strategies: Larry Williams](https://www.quantifiedstrategies.com/larry-williams/)
- [Kagels Trading: Larry Williams 소개(독일어)](https://www.kagels-trading.de/larry-williams-trader/)
- [Elite Trader 포럼 스레드(논란 관련)](https://www.elitetrader.com/et/threads/larry-williams.379087/post-5953136)
- [Wiley: Long-Term Secrets to Short-Term Trading 목차](https://catalogimages.wiley.com/images/db/pdf/0471297224.pdf)
- [OptionsTradingIQ: 책 요약](https://optionstradingiq.com/long-term-secrets-to-short-term-trading/)
- [TradingView: 변동성 돌파 스크립트](https://in.tradingview.com/script/ZHInQrDP-Larry-Williams-Volatility-Breakout-Jayadev-Rana/)
- [LuxAlgo: Volatility Breakout](https://www.luxalgo.com/library/concept/volatility-breakout/)
- [TradingView: Oops 전략](https://in.tradingview.com/script/7Gqs0Sqn-Larry-Williams-Oops-Strategy)
- [TraderLion: Oops 반전](https://traderlion.com/quick-reads/the-oops-reversal-entry-setup-tactic-traders-handbook-educational-article/)
- [RoboForex: Smash Day](https://roboforex.com/blog/education/catch-your-smash-day-with-larry-williams/)
- [MQL5: Hidden Smash Day](https://www.mql5.com/en/articles/21391)
- [TradingView: 요일 효과 재검증](https://ar.tradingview.com/chart/SP1!/ngd9QwLT-Trading-day-of-the-week-TDW-Back-test-and-Statistics/)
- [Investing.com: 월중 거래일 표기](https://www.investing.com/analysis/the-statistically-best-days-of-the-month-to-trade-200134813)
- [Quantified Strategies: 월말·월초 전략](https://quantifiedstrategies.substack.com/p/turn-of-the-month-strategy)
- [TradingView: COT 지수](https://www.tradingview.com/script/FDi7l1v6-COT-Index)
- [Barchart: COT Index](https://www.barchart.com/education/technical-indicators/cot-index)
- [Elite Trader: 자금 관리 공식](https://www.elitetrader.com/et/threads/using-larry-williams-money-management-formula-in-fx.156889)
- [Wikipedia: Ultimate oscillator](https://en.wikipedia.org/wiki/Ultimate_oscillator)
- [Barchart: Williams %R](https://www.barchart.com/education/technical-indicators/percent_r)
- [StockCharts: 래리 윌리엄스 도구 3가지(WillVal)](https://articles.stockcharts.com/article/stockcharts-insider-three-larry-williams-tools-to-fine-tune-your-screening-picks/)
- [The Chartist: 청산 규칙 검증](https://www.thechartist.com.au/?p=5953)
- [Emini-Watch: 베일아웃](https://emini-watch.com/emini-trading/trading-with-larry-williams)
- [RogueQuant: 15개 시장 재검증](https://roguequant.substack.com/p/i-backtested-larry-williams-trading)
- [Stock Trader's Almanac: 중간선거 바닥](https://stocktradersalmanac.com/Alert/20220428_2.aspx)
- [Kagels Trading: 거래 시장](https://www.kagels-trading.de/larry-williams-trader/)
- [Benzinga 인터뷰](https://feeds2.benzinga.com/markets/futures/10/06/321532/making-millions-with-commodities-benzinga-s-exclusive-interview-with-la)
- [Wiley: The Right Stock at the Right Time](https://gov.wiley.com/WileyCDA/WileyTitle/productCd-047143051X.html)
