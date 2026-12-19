# 버전: 20261219-04 (BRKB·BFB 이름 바꿔 받기) / 20261219-03 (마지막 날짜 확인용 출력 추가) / 20261219-02 (S&P500 전체로 확대. 종목별 마지막 시세일 표시, 받지 못한 종목은 따로 목록. 저장·웹페이지는 아직 없음)
#       / 20261219-01 (5종목 시험판)
# 하는 일: 미국 S&P500 종목에 한국과 똑같은 4가지 조건을 계산해서, 점수 높은 순으로 로그에 보여 줍니다.
#          ① 추세   : 종가가 주봉 45선 위 + 45선이 내려가지 않음
#          ② 시장이김: 최근 26주 수익률이 S&P500 지수보다 높음
#          ③ 거래대금 폭발: 최근 4주 평균 거래대금 ÷ 그 전 26주 평균 ≥ 2.0
#          ④ 과열 아님: 종가가 45선보다 15% 넘게 위가 아님
# 계산 함수(evaluate)는 한국용 screen_top30.py 의 것을 그대로 빌려 씁니다.
#   → 기준 숫자(45주, 26주, 2.0배 등)는 screen_top30.py 한 곳만 고치면 한국·미국이 같이 바뀝니다.
# 주의: 판단 근거를 보여 주는 도구이고, 사라/팔아라는 뜻이 아닙니다.
import os                                       # 실행할 때 넘겨 주는 설정값을 읽는 도구
import time                                     # 잠깐 쉬는 도구 (사이트에 부담을 덜 주려고)
import FinanceDataReader as fdr                 # 주식 시세를 가져오는 무료 도구
from screen_top30 import evaluate               # 한국용 파일에서 '조건 계산' 함수만 빌려 옴

# ===== 여기만 바꾸면 됩니다 =====
FALLBACK = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"]   # S&P500 목록을 못 받았을 때 대신 쓸 5종목
START = "2025-01-01"                                   # 이 날짜부터의 시세를 받음 (주봉 49개 이상 필요)
INDEX = "US500"                                        # 비교할 시장 = S&P500 지수
SHOW = 40                                              # 로그에 보여 줄 위쪽 종목 수
PAUSE = 0.2                                            # 종목 사이에 쉬는 시간(초)
ALIAS = {"BRKB": "BRK-B", "BFB": "BF-B"}               # 목록의 이름 → 시세 사이트에서 쓰는 이름 (점 대신 - 를 쓰는 종목)


def load(code):
    """종목(또는 지수) 하나의 일별 시세를 받아 옵니다.
    종가나 거래량이 비어 있는 줄(장이 안 끝난 오늘 줄 등)은 버립니다. ← Colab에서 겪은 nan 문제 방지"""
    df = fdr.DataReader(code, START)
    return df.dropna(subset=["Close", "Volume"])


def load_retry(code):
    """한 번 실패하면 잠깐 쉬었다가 한 번 더 시도합니다. (일시적인 접속 실패 대비)"""
    try:
        return load(code)
    except Exception:
        time.sleep(1.5)
        return load(code)


def get_tickers():
    """S&P500 종목 이름표(티커) 목록을 받아 옵니다. 실패하면 5종목짜리 예비 목록을 씁니다."""
    try:
        lst = fdr.StockListing("S&P500")
        col = "Symbol" if "Symbol" in lst.columns else lst.columns[0]
        names = dict(zip(lst[col], lst["Name"])) if "Name" in lst.columns else {}
        tickers = [str(s).strip() for s in lst[col].dropna()]
        print("S&P500 목록 받음:", len(tickers), "종목")
        return tickers, names
    except Exception as e:
        print("S&P500 목록을 못 받음 → 예비 5종목으로 대신 진행:", e)
        return FALLBACK, {}


def mark(v):
    """True → O, False → X, 값 없음 → - 로 바꿔서 보여 줍니다."""
    return "-" if v is None else ("O" if v else "X")


def main():
    # [확인용] 애플의 '받은 그대로' 마지막 3줄을 보여 줌 → 마지막 날 거래량이 비어 있는지 눈으로 확인
    try:
        print("[확인용] AAPL 받은 그대로 마지막 3줄:")
        print(fdr.DataReader("AAPL", START).tail(3).to_string())
        print("[확인용] US500 받은 그대로 마지막 3줄:")
        print(fdr.DataReader(INDEX, START).tail(3).to_string())
        print()
    except Exception as e:
        print("[확인용] 실패:", e)
    idx = load(INDEX)                                  # 시장 지수 시세 (모든 종목이 같이 씀)
    idx_last = idx.index[-1].date()
    print("지수", INDEX, "마지막 날짜:", idx_last)

    tickers, names = get_tickers()
    limit = int(os.environ.get("LIMIT", "0") or 0)      # 버튼 실행 때 적은 개수 (0이면 전체)
    if limit > 0:
        tickers = tickers[:limit]
        print("시험용으로 앞의 %d종목만 계산합니다." % limit)
    print()

    rows, failed, stale = [], [], []
    for t in tickers:
        code = ALIAS.get(t, t.replace(".", "-"))       # 표에 있으면 표대로, 아니면 점(.)을 -로 바꿔서 받음
        try:                                           # 한 종목이 실패해도 나머지는 계속 계산
            df = load_retry(code)
            r = evaluate(df, idx)
        except Exception as e:
            failed.append((t, str(e)[:60]))
            continue
        finally:
            time.sleep(PAUSE)
        if r is None:                                  # 주 수가 모자란 경우(상장한 지 얼마 안 됨 등)
            failed.append((t, "시세가 모자람"))
            continue
        last = df.index[-1].date()                     # 이 종목의 마지막 시세 날짜
        if last != idx_last:
            stale.append((t, str(last)))               # 지수보다 날짜가 뒤처진 종목 기록
        r["티커"], r["마지막일"] = t, str(last)
        rows.append(r)

    # 점수 높은 순, 같으면 거래대금 배수 큰 순으로 정렬
    rows.sort(key=lambda r: (-r["점수"], -(r["거래대금배수"] or 0)))

    head = "{:<7}{:>9}{:>9}{:>9}{:>5}{:>5}{:>5}{:>5}{:>8}{:>10}{:>8}{:>5}  {}"
    print("===== 위쪽 %d종목 (점수 높은 순) =====" % min(SHOW, len(rows)))
    print(head.format("종목", "종가", "45선", "45선대비%", "추세", "시장", "대금", "과열X",
                      "26주%", "시장26주%", "대금배수", "점수", "마지막일"))
    for r in rows[:SHOW]:
        print(head.format(r["티커"], r["주봉종가"], r["45선"], r["45선대비%"], mark(r["추세"]), mark(r["시장이김"]),
                          mark(r["거래대금폭발"]), mark(r["과열아님"]), r["수익률26주%"], r["시장26주%"],
                          r["거래대금배수"], r["점수"], r["마지막일"]))

    print()
    print("===== 요약 =====")
    print("계산 성공 %d종목 / 확인 못 함 %d종목" % (len(rows), len(failed)))
    for s in (4, 3, 2, 1, 0):                          # 점수별 종목 수
        print("  %d점: %d종목" % (s, sum(1 for r in rows if r["점수"] == s)))
    burst = [r["티커"] for r in rows if r["거래대금폭발"]]
    print("거래대금 폭발 O:", len(burst), "종목", burst[:30])
    print("지수보다 마지막 날짜가 뒤처진 종목: %d개" % len(stale), stale[:10])
    if failed:
        print("확인 못 함 목록(앞 20개):", failed[:20])
    print("※ 종가·45선은 달러를 정수로 반올림한 값입니다. 판단 근거일 뿐 매수·매도 권유가 아닙니다.")


if __name__ == "__main__":
    main()
