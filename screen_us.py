# 버전: 20261219-01 (시험 단계: 5종목, 결과는 깃허브 실행 로그에 표로만 보여줌. 저장·웹페이지는 아직 없음)
# 하는 일: 미국 주식 몇 종목에 한국과 똑같은 4가지 조건을 계산해서 보여 줍니다.
#          ① 추세   : 종가가 주봉 45선 위 + 45선이 내려가지 않음
#          ② 시장이김: 최근 26주 수익률이 S&P500 지수보다 높음
#          ③ 거래대금 폭발: 최근 4주 평균 거래대금 ÷ 그 전 26주 평균 ≥ 2.0
#          ④ 과열 아님: 종가가 45선보다 15% 넘게 위가 아님
# 계산 함수(evaluate)는 한국용 screen_top30.py 의 것을 그대로 빌려 씁니다.
#   → 기준 숫자(45주, 26주, 2.0배 등)는 screen_top30.py 한 곳만 고치면 한국·미국이 같이 바뀝니다.
# 주의: 판단 근거를 보여 주는 도구이고, 사라/팔아라는 뜻이 아닙니다.
import FinanceDataReader as fdr                 # 주식 시세를 가져오는 무료 도구
from screen_top30 import evaluate               # 한국용 파일에서 '조건 계산' 함수만 빌려 옴

# ===== 여기만 바꾸면 됩니다 =====
TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"]   # 시험할 종목 (종목 이름표=티커)
START = "2025-01-01"                                   # 이 날짜부터의 시세를 받음 (주봉 49개 이상 필요)
INDEX = "US500"                                        # 비교할 시장 = S&P500 지수


def load(code):
    """종목(또는 지수) 하나의 일별 시세를 받아 옵니다.
    종가나 거래량이 비어 있는 줄(장이 안 끝난 오늘 줄 등)은 버립니다. ← Colab에서 겪은 nan 문제 방지"""
    df = fdr.DataReader(code, START)
    return df.dropna(subset=["Close", "Volume"])


def mark(v):
    """True → O, False → X, 값 없음 → - 로 바꿔서 보여 줍니다."""
    return "-" if v is None else ("O" if v else "X")


def main():
    idx = load(INDEX)                                  # 시장 지수 시세 (모든 종목이 같이 씀)
    print("지수", INDEX, "마지막 날짜:", idx.index[-1].date())
    print()
    head = "{:<7}{:>9}{:>9}{:>9}{:>5}{:>5}{:>5}{:>5}{:>8}{:>8}{:>7}{:>5}"
    print(head.format("종목", "종가", "45선", "45선대비%", "추세", "시장", "대금", "과열X",
                      "26주%", "시장26주%", "대금배수", "점수"))
    for t in TICKERS:
        try:                                           # 한 종목이 실패해도 나머지는 계속 계산
            r = evaluate(load(t), idx)
        except Exception as e:                         # 실패 이유를 보여 주고 다음 종목으로
            print(t, "확인 못 함:", e)
            continue
        if r is None:                                  # 주 수가 모자란 경우
            print(t, "확인 못 함: 시세가 모자람")
            continue
        print(head.format(t, r["주봉종가"], r["45선"], r["45선대비%"], mark(r["추세"]), mark(r["시장이김"]),
                          mark(r["거래대금폭발"]), mark(r["과열아님"]), r["수익률26주%"], r["시장26주%"],
                          r["거래대금배수"], r["점수"]))
    print()
    print("기준일(주봉 마지막 날):", r["주봉기준일"] if r else "-")
    print("※ 종가·45선은 달러를 정수로 반올림한 값입니다. 판단 근거일 뿐 매수·매도 권유가 아닙니다.")


if __name__ == "__main__":
    main()
