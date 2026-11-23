"""데이터 수집 + 로컬 캐시.

- 공포탐욕지수 (2011-01-03 ~ 현재)
  1) 주 데이터: https://github.com/whit3rabbit/fear-greed-data 의 fear-greed.csv
     (2011~2021-01 은 과거 아카이브, 2021-02 이후는 CNN 엔드포인트에서 매 평일 자동 갱신)
  2) 보충: 위 CSV 가 아직 반영하지 못한 최신 날짜만 CNN 비공식 API 로 채운다
     (참고: https://gapal.tistory.com/82)
  결과는 data/fear_greed.csv 에 저장 (네트워크 실패 시 캐시 사용).
- 주가: yfinance 수정주가(auto_adjust=True, 분할·배당 반영), data/prices/<티커>.csv 캐시.
"""
from __future__ import annotations

import datetime as dt
import io
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
FG_CSV = DATA_DIR / "fear_greed.csv"
PRICE_DIR = DATA_DIR / "prices"

FG_GITHUB_CSV = "https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed.csv"
FG_CNN_URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{start}"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


def _fetch_github() -> pd.DataFrame:
    r = requests.get(FG_GITHUB_CSV, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df = df.rename(columns={"Date": "date", "Fear Greed": "score", "Rating": "rating"})
    df["date"] = pd.to_datetime(df["date"])
    df["source"] = "whit3rabbit"
    return df[["date", "score", "rating", "source"]]


def _fetch_cnn(start: str) -> pd.DataFrame:
    r = requests.get(FG_CNN_URL.format(start=start), headers=UA, timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json()["fear_and_greed_historical"]["data"])
    df["date"] = pd.to_datetime(df["x"], unit="ms", utc=True).dt.tz_localize(None).dt.normalize()
    df = df.rename(columns={"y": "score"})
    df["source"] = "cnn"
    return df[["date", "score", "rating", "source"]].drop_duplicates("date", keep="last")


def load_fear_greed(update: bool = True) -> pd.DataFrame:
    """date 인덱스, columns = score(0~100), rating(CNN 등급, 소문자), source."""
    cached = pd.read_csv(FG_CSV, parse_dates=["date"]) if FG_CSV.exists() else None
    df = cached
    if update:
        try:
            base = _fetch_github()
            try:
                start = (base["date"].max() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
                tail = _fetch_cnn(start)
                tail = tail[tail["date"] > base["date"].max()]
            except Exception as e:
                print(f"[경고] CNN 최신값 보충 실패 (GitHub CSV 만 사용): {e}")
                tail = base.iloc[0:0]
            df = pd.concat([base, tail]).drop_duplicates("date", keep="first").sort_values("date")
            FG_CSV.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(FG_CSV, index=False)
        except Exception as e:
            if cached is None:
                raise
            print(f"[경고] 공포탐욕지수 갱신 실패, 캐시 사용: {e}")
    df = df.copy()
    df["rating"] = df["rating"].str.lower().str.strip()
    return df.set_index("date").sort_index()


def load_prices(ticker: str, update: bool = True) -> pd.DataFrame:
    """date 인덱스, columns = Open, High, Low, Close, Volume (수정주가)."""
    path = PRICE_DIR / f"{ticker}.csv"
    cached = pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None
    stale = cached is None or (dt.date.today() - cached.index[-1].date()).days > 0
    if update and stale:
        import yfinance as yf

        df = yf.download(ticker, period="max", auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "Close"])
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        df.index.name = "date"
        if df.empty:
            if cached is None:
                raise RuntimeError(f"{ticker} 주가를 받지 못했습니다")
            return cached
        PRICE_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(path)
        return df
    if cached is None:
        raise RuntimeError(f"{ticker} 캐시가 없습니다 (update=True 로 실행하세요)")
    return cached


# ---------------------------------------------------------------- 시가총액 1위 분석용
CLOSE_DIR = DATA_DIR / "prices_close"
MCAP_DIR = DATA_DIR / "marketcap"
MCAP_URL = "https://companiesmarketcap.com/{slug}/marketcap/"


def load_close(ticker: str, update: bool = True) -> pd.Series:
    """분할만 반영하고 배당은 반영하지 않은 종가 (주가 수익률용). data/prices_close/<티커>.csv 캐시."""
    path = CLOSE_DIR / f"{ticker}.csv"
    cached = pd.read_csv(path, index_col=0, parse_dates=True)["Close"] if path.exists() else None
    stale = cached is None or (dt.date.today() - cached.index[-1].date()).days > 0
    if update and stale:
        import yfinance as yf

        df = yf.download(ticker, period="max", auto_adjust=False, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        s = df["Close"].dropna()
        s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
        s.index.name = "date"
        if not s.empty:
            CLOSE_DIR.mkdir(parents=True, exist_ok=True)
            s.to_frame("Close").to_csv(path)
            return s
    if cached is None:
        raise RuntimeError(f"{ticker} 종가 캐시가 없습니다 (update=True 로 실행하세요)")
    return cached


def load_marketcap(slug: str, update: bool = True) -> pd.Series:
    """companiesmarketcap.com 시가총액 기록(1996~, 처음엔 월말·최근은 주 단위, 달러).
    페이지에 들어 있는 차트 데이터(data = [{d: 유닉스초, m: 시총/10만 달러}])를 읽는다.
    data/marketcap/<slug>.csv 캐시."""
    import json
    import re

    path = MCAP_DIR / f"{slug}.csv"
    cached = pd.read_csv(path, index_col=0, parse_dates=True)["mcap"] if path.exists() else None
    stale = cached is None or (dt.date.today() - cached.index[-1].date()).days > 3
    if update and stale:
        try:
            r = requests.get(MCAP_URL.format(slug=slug), headers=UA, timeout=30)
            r.raise_for_status()
            arr = json.loads(re.search(r"data = (\[\{.*?\}\]);", r.text).group(1))
            s = pd.Series([x["m"] * 1e5 for x in arr],
                          index=pd.to_datetime([x["d"] for x in arr], unit="s").normalize(), name="mcap")
            s.index.name = "date"
            s = s[~s.index.duplicated(keep="last")].sort_index()
            MCAP_DIR.mkdir(parents=True, exist_ok=True)
            s.to_frame().to_csv(path)
            return s
        except Exception:
            if cached is None:
                raise
    if cached is None:
        raise RuntimeError(f"{slug} 시가총액 캐시가 없습니다 (update=True 로 실행하세요)")
    return cached
