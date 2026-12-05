"""전략 등록소. 새 전략 모듈을 만들면 MODULES 에 추가한다.

각 모듈은 build(ctx) -> list[Strategy] 를 제공한다.
ctx 는 build.py 의 Context (fear_greed 등 지표를 지연 로딩).
"""
from . import fear_greed, vix

MODULES = [fear_greed, vix]
