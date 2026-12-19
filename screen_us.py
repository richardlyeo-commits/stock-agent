# 버전: 20261219-07 (차트에 과거 살·팔 신호 표시) / 20261219-06 (상세 보기용 차트 자료 us_charts.json 추가) / 20261219-05 (결과를 us_screen.json 으로 저장, 종가·45선을 달러 소수점 둘째 자리까지) / 20261219-04 (BRKB·BFB 이름 바꿔 받기)
#       / 20261219-03 (마지막 날짜 확인용 출력) / 20261219-02 (S&P500 전체로 확대) / 20261219-01 (5종목 시험판)
# 하는 일: 미국 S&P500 종목에 한국과 똑같은 4가지 조건을 계산해서, 점수 높은 순으로 로그에 보여 주고
#          전체 결과를 us_screen.json 파일로 저장합니다. (화면: us.html)
#          ① 추세   : 종가가 주봉 45선 위 + 45선이 내려가지 않음
#          ② 시장이김: 최근 26주 수익률이 S&P500 지수보다 높음
#          ③ 거래대금 폭발: 최근 4주 평균 거래대금 ÷ 그 전 26주 평균 ≥ 2.0
#          ④ 과열 아님: 종가가 45선보다 15% 넘게 위가 아님
# 계산 함수(evaluate)는 한국용 screen_top30.py 의 것을 그대로 빌려 씁니다.
#   → 기준 숫자(45주, 26주, 2.0배 등)는 screen_top30.py 한 곳만 고치면 한국·미국이 같이 바뀝니다.
# 주의: 판단 근거를 보여 주는 도구이고, 사라/팔아라는 뜻이 아닙니다.
#       시세 제공처가 '마지막 날 종가'를 비워서 줄 때가 있어, 그런 줄은 버립니다(그래서 하루 전 기준이 될 수 있음).
import json                                     # 결과를 파일로 저장하는 도구
import os                                       # 실행할 때 넘겨 주는 설정값을 읽는 도구
import time                                     # 잠깐 쉬는 도구 (사이트에 부담을 덜 주려고)
from collections import Counter                 # 가장 많이 나온 값을 세는 도구
from datetime import datetime, timedelta, timezone
import FinanceDataReader as fdr                 # 주식 시세를 가져오는 무료 도구
from screen_top30 import evaluate, make_chart   # 한국용 파일에서 '조건 계산'과 '차트 자료 만들기' 함수만 빌려 옴

# ===== 여기만 바꾸면 됩니다 =====
FALLBACK = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"]   # S&P500 목록을 못 받았을 때 대신 쓸 5종목
START = "2025-01-01"                                   # 이 날짜부터의 시세를 받음 (주봉 49개 이상 필요)
INDEX = "US500"                                        # 비교할 시장 = S&P500 지수
SHOW = 40                                              # 로그에 보여 줄 위쪽 종목 수
PAUSE = 0.2                                            # 종목 사이에 쉬는 시간(초)
OUT = "us_screen.json"                                 # 결과를 저장할 파일 이름
OUT_CHARTS = "us_charts.json"                          # 차트 자료를 저장할 파일 이름
CHART_MIN_SCORE = 3                                    # 이 점수 이상인 종목(과 거래대금 폭발 종목)만 차트 자료를 만듦 (파일이 너무 커지지 않게)
ALIAS = {"BRKB": "BRK-B", "BFB": "BF-B"}               # 목록의 이름 → 시세 사이트에서 쓰는 이름 (점 대신 - 를 쓰는 종목)
KST = timezone(timedelta(hours=9))                     # 한국 시간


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
    """S&P500 종목 이름표(티커)·회사 이름·업종 목록을 받아 옵니다. 실패하면 5종목짜리 예비 목록을 씁니다."""
    try:
        lst = fdr.StockListing("S&P500")
        col = "Symbol" if "Symbol" in lst.columns else lst.columns[0]
        names = dict(zip(lst[col], lst["Name"])) if "Name" in lst.columns else {}
        sectors = dict(zip(lst[col], lst["Sector"])) if "Sector" in lst.columns else {}
        tickers = [str(s).strip() for s in lst[col].dropna()]
        print("S&P500 목록 받음:", len(tickers), "종목")
        return tickers, names, sectors
    except Exception as e:
        print("S&P500 목록을 못 받음 → 예비 5종목으로 대신 진행:", e)
        return FALLBACK, {}, {}


def mark(v):
    """True → O, False → X, 값 없음 → - 로 바꿔서 보여 줍니다."""
    return "-" if v is None else ("O" if v else "X")


def main():
    # [확인용] 애플의 '받은 그대로' 마지막 3줄을 보여 줌 → 마지막 날 종가가 비어 있는지 눈으로 확인
    try:
        print("[확인용] AAPL 받은 그대로 마지막 3줄:")
        print(fdr.DataReader("AAPL", START).tail(3).to_string())
        print()
    except Exception as e:
        print("[확인용] 실패:", e)
    idx = load(INDEX)                                  # 시장 지수 시세 (모든 종목이 같이 씀)
    idx_last = idx.index[-1].date()
    print("지수", INDEX, "마지막 날짜:", idx_last)

    tickers, names, sectors = get_tickers()
    limit = int(os.environ.get("LIMIT", "0") or 0)      # 버튼 실행 때 적은 개수 (0이면 전체)
    if limit > 0:
        tickers = tickers[:limit]
        print("시험용으로 앞의 %d종목만 계산합니다." % limit)
    print()

    rows, failed, stale, charts = [], [], [], {}
    for t in tickers:
        code = ALIAS.get(t, t.replace(".", "-"))       # 표에 있으면 표대로, 아니면 점(.)을 -로 바꿔서 받음
        try:                                           # 한 종목이 실패해도 나머지는 계속 계산
            df = load_retry(code)
            r = evaluate(df, idx, nd=2)                # nd=2 : 달러라서 소수점 둘째 자리까지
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
        r["티커"], r["이름"], r["업종"], r["마지막일"] = t, str(names.get(t, "")), str(sectors.get(t, "")), str(last)
        r["차트"] = False                              # 화면에서 상세 보기(차트)를 쓸 수 있는 종목인지
        if r["점수"] >= CHART_MIN_SCORE or r["거래대금폭발"]:
            try:
                charts[t] = make_chart(df, nd=2, idx=idx)       # 일봉·주봉·월봉 차트 자료 (실패해도 점검 결과는 유지)
                r["차트"] = True
            except Exception as e:
                print("차트 자료 실패", t, e)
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

    by_score = {s: sum(1 for r in rows if r["점수"] == s) for s in (4, 3, 2, 1, 0)}   # 점수별 종목 수
    burst = [r["티커"] for r in rows if r["거래대금폭발"]]
    print()
    print("===== 요약 =====")
    print("계산 성공 %d종목 / 확인 못 함 %d종목" % (len(rows), len(failed)))
    for s in (4, 3, 2, 1, 0):
        print("  %d점: %d종목" % (s, by_score[s]))
    print("거래대금 폭발 O:", len(burst), "종목", burst[:30])
    print("지수보다 마지막 날짜가 뒤처진 종목: %d개" % len(stale), stale[:10])
    if failed:
        print("확인 못 함 목록(앞 20개):", failed[:20])
    print("※ 판단 근거일 뿐 매수·매도 권유가 아닙니다.")

    # ===== 결과 저장 (화면 us.html 이 이 파일을 읽습니다) =====
    last_dates = Counter(r["마지막일"] for r in rows)   # 종목들의 마지막 날짜 중 가장 흔한 날짜 = '종목 기준일'
    result = {
        "버전": "20261219-07",
        "계산시각": datetime.now(KST).isoformat(timespec="seconds"),
        "지수기준일": str(idx_last),
        "종목기준일": last_dates.most_common(1)[0][0] if last_dates else None,
        "만점": 4,
        "시험개수": limit,                              # 0이면 전체 계산, 아니면 시험용으로 일부만
        "요약": {"계산성공": len(rows), "확인못함": len(failed), "점수별": {str(k): v for k, v in by_score.items()},
                 "거래대금폭발": burst, "날짜뒤처짐": len(stale)},
        "종목": rows,
        "확인못함": [{"티커": t, "이유": why} for t, why in failed],
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))     # 용량을 줄이려고 빽빽하게 저장
    print("저장 완료:", OUT, "(%d종목)" % len(rows))
    with open(OUT_CHARTS, "w", encoding="utf-8") as f:                      # 차트 자료는 따로 저장 (상세 보기를 열 때만 읽음)
        json.dump({"계산시각": result["계산시각"], "차트": charts}, f, ensure_ascii=False, separators=(",", ":"))
    print("저장 완료:", OUT_CHARTS, "(%d종목, %d KB)" % (len(charts), os.path.getsize(OUT_CHARTS) // 1024))


if __name__ == "__main__":
    main()
