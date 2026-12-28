# 버전: 2026-12-28-01 (최소 10억 · 거래량 2배↑ · 월봉10선 +15% 초입 · 45주선 · 윗꼬리/이격/손절가 추가)
# 이전: 20261205-02 (후보마다 차트·상세 자료도 함께 저장)
# 이전: 20261202-04 (월봉 10선 상승 추세 조건 추가)
# 이전: 20261202-03 (상장 목록을 못 받으면 KIND(한국거래소 공시) → 네이버 증권 순서로 직접 읽음)
# 하는 일: 코스피·코스닥 전체 종목에서 아래 조건에 맞는 종목을 골라 screen.json 으로 저장합니다.
#   ① 월봉(30일 단위) 종가가 10선을 "이번에 새로" 돌파   (analyze.py 와 같은 계산 방식)
#   ② 최근 30일 수익률이 같은 기간 시장(지수)보다 높음      (시장을 이김)
#   ③ 맨스필드 상대강도(월봉 기준) 0 초과                   (평소보다 시장 대비 강해짐)
#   ④ 월봉 10선이 3봉(약 90일) 전보다 높음 (상승 추세)
#   ⑤ 하루 평균 거래대금 1억 원 이상                         (거래가 너무 적은 종목은 제외)
import io
import json
import re
import time
import requests                              # 인터넷 페이지를 받는 도구 (FinanceDataReader 설치 때 같이 설치됨)
from concurrent.futures import ThreadPoolExecutor, as_completed   # 여러 종목을 동시에 받는 도구
from datetime import datetime
import pandas as pd
import FinanceDataReader as fdr
import analyze                                   # 같은 폴더의 analyze.py 에서 월봉 계산 함수를 빌려 씁니다

MIN_AMOUNT = 10e8       # 하루 평균 거래대금 최소값 (10억 원, 소형 잡주 제외)
MIN_VOL_RATIO = 2.0     # 직전 3개월 평균 대비 거래량 배수 최소값 (2배 이상)
MAX_M10_GAP_PCT = 15.0  # 월봉 10선 대비 최대 이격% (이미 급등한 과열 종목 제외)
WEEK_MA = 45            # 주봉 장기 추세선 (약 10개월선)
WORKERS = 8             # 동시에 받을 종목 수 (너무 크면 네이버가 막을 수 있음)
KEEP = 60               # 화면에 보여줄 후보 최대 개수


def kind_listing():
    """한국거래소 KIND 사이트의 '상장법인 목록'을 받습니다. (코스피 stockMkt, 코스닥 kosdaqMkt)"""
    parts = []
    for mk, market in (("stockMkt", "KOSPI"), ("kosdaqMkt", "KOSDAQ")):
        r = requests.get("https://kind.krx.co.kr/corpgeneral/corpList.do",
                         params={"method": "download", "searchType": "13", "marketType": mk},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        print(f"KIND {market}: 응답 {r.status_code}, 글자 {len(r.content):,}")
        t = pd.read_html(io.StringIO(r.content.decode("euc-kr", errors="ignore")))[0]   # 표 읽기
        parts.append(pd.DataFrame({"Code": t["종목코드"].astype(str).str.zfill(6),
                                   "Name": t["회사명"], "Market": market}))
    return pd.concat(parts)


def naver_listing():
    """네이버 증권 '시가총액' 페이지에서 종목 코드·이름을 직접 읽습니다. (코스피 sosok=0, 코스닥 sosok=1)
    한 페이지에 50종목씩 있고, 새 종목이 더 안 나오면 끝난 것입니다."""
    rows = []
    for sosok, market in ((0, "KOSPI"), (1, "KOSDAQ")):
        seen = set()
        for page in range(1, 80):
            r = requests.get("https://finance.naver.com/sise/sise_market_sum.aspx",
                             params={"sosok": sosok, "page": page},
                             headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.naver.com/", "Accept-Language": "ko-KR,ko;q=0.9"}, timeout=20)
            r.encoding = "euc-kr"                                     # 네이버 글자 방식
            found = re.findall(r'/item/main\.naver\?code=(\d{6})"[^>]*class="tltle"[^>]*>([^<]+)<', r.text)
            new = [(c, n.strip()) for c, n in found if c not in seen]
            if page == 1:                                             # 첫 페이지 상태를 로그에 남겨 문제를 찾기 쉽게
                print(f"네이버 {market} 1쪽: 응답 {r.status_code}, 글자 {len(r.text):,}, 종목 {len(found)}개")
                if not found:
                    print("  받은 내용 앞부분:", r.text[:300].replace("\n", " "))
            if not new:
                break
            seen.update(c for c, _ in new)
            rows += [{"Code": c, "Name": n, "Market": market} for c, n in new]
            time.sleep(0.2)
    return pd.DataFrame(rows)


def get_listing():
    """전체 상장 종목 목록을 받습니다. 한 방법이 막히면 다음 방법을 시도합니다."""
    tries = [lambda: fdr.StockListing("KRX"),
             lambda: pd.concat([fdr.StockListing("KOSPI").assign(Market="KOSPI"),
                                fdr.StockListing("KOSDAQ").assign(Market="KOSDAQ")]),
             kind_listing, naver_listing]                       # 앞의 방법이 모두 막히면 네이버 페이지에서 직접
    for t in tries:
        try:
            lst = t()
            print(f"목록 {len(lst):,}개 받음")
            if len(lst) > 500:                    # 너무 적게 받았으면 실패로 봄
                return lst
        except Exception as e:
            print(f"목록 받기 실패: {type(e).__name__}: {e}")
    raise SystemExit("상장 종목 목록을 받지 못했습니다. 잠시 뒤 다시 실행해 주세요.")


def check(code, name, market, idx):
    """종목 하나를 검사해서 후보면 사전(dict)을, 아니면 None을 돌려줍니다."""
    df = None
    for _ in range(3):                            # 일시 오류는 3번까지 다시 시도
        try:
            df = fdr.DataReader(code, analyze.start)
            break
        except Exception:
            time.sleep(1)
    if df is None or len(df) < 260:               # 상장한 지 얼마 안 된 종목은 건너뜀
        return "skip", None
    df = df[(df["Close"] > 0)].dropna(subset=["Close", "Volume"])
    amount = float((df["Close"] * df["Volume"]).tail(20).mean())   # 최근 20일 하루 평균 거래대금
    if amount < MIN_AMOUNT:
        return "skip", None
    m = analyze.to_months(df)
    st, ma = analyze.state(m, analyze.M_N)
    if st != "새로 돌파":
        return "ok", None
    if len(ma.dropna()) <= analyze.M_SLOPE:                        # 10선 자료가 모자라면 판단 불가
        return "ok", None
    slope = float((ma.iloc[-1] / ma.iloc[-1 - analyze.M_SLOPE] - 1) * 100)   # 10선이 3봉 동안 몇 % 변했나
    if slope <= 0:                                                 # 10선이 내려가는 중이면 탈락
        return "ok", None
    ix = idx[market]["Close"].reindex(m.index, method="ffill")     # 각 월봉 마지막 날의 지수
    r30 = float((m["close"].iloc[-1] / m["close"].iloc[-2] - 1) * 100)   # 최근 30일 수익률
    mk30 = float((ix.iloc[-1] / ix.iloc[-2] - 1) * 100)                  # 같은 기간 시장 수익률
    rs = m["close"] / ix                                           # 상대강도 선
    mans = float((rs.iloc[-1] / rs.rolling(analyze.M_N).mean().iloc[-1] - 1) * 100)   # 맨스필드(월봉)
    per_day = m["vol"] / m["days"]
    base = per_day.iloc[-4:-1].mean()                              # 직전 3개 월봉의 하루 평균 거래량
    vr = float(per_day.iloc[-1] / base) if base > 0 else None
    m10_gap = float((m["close"].iloc[-1] / ma.iloc[-1] - 1) * 100)
    if r30 - mk30 <= 0 or mans <= 0:                               # 시장을 못 이기면 탈락
        return "ok", None
    if vr is None or vr < MIN_VOL_RATIO:                           # 거래량 2배 미만 탈락
        return "ok", None
    if m10_gap > MAX_M10_GAP_PCT:                                  # 이미 +15% 넘게 뜬 과열 종목 제외
        return "ok", None

    # 45주선 (주봉 마감 기준)
    w_close = df["Close"].resample("W-FRI").last().dropna()
    w45 = float(w_close.rolling(WEEK_MA).mean().iloc[-1]) if len(w_close) >= WEEK_MA else None
    w45_gap = round(float((df["Close"].iloc[-1] / w45 - 1) * 100), 1) if w45 else None

    # 최근 일봉 윗꼬리 비율% · 20일 이격% · 기준 손절(-6%) / 목표(+15%)
    last_d = df.iloc[-1]
    rng = max(1.0, float(last_d["High"] - last_d["Low"]))
    upper_wick_pct = round(float((last_d["High"] - max(last_d["Open"], last_d["Close"])) / rng * 100), 1)
    ma20 = float(df["Close"].rolling(20).mean().iloc[-1])
    gap20 = round(float((last_d["Close"] / ma20 - 1) * 100), 1) if ma20 > 0 else None
    close_now = float(m["close"].iloc[-1])
    unit = 10 if close_now < 10000 else 100

    return "ok", {"이름": name, "코드": code, "시장": market, "종가": close_now,
                  "월봉10선대비%": round(m10_gap, 1), "월봉10선기울기%": round(slope, 1),
                  "주봉45선": None if w45 is None else round(w45), "주봉45선대비%": w45_gap,
                  "30일수익률": round(r30, 1), "시장30일": round(mk30, 1), "시장이김30일": round(r30 - mk30, 1),
                  "맨스필드월": round(mans, 1), "거래량배수": round(vr, 2),
                  "일거래대금억": round(amount / 1e8, 1),
                  "윗꼬리비율%": upper_wick_pct, "일20일이격%": gap20,
                  "기준손절가": int(round(close_now * 0.94 / unit) * unit),
                  "기준목표가": int(round(close_now * 1.15 / unit) * unit)}


def main():
    lst = get_listing()
    idx = {mk: fdr.DataReader(code, analyze.start).sort_index() for mk, code in analyze.INDEX.items()}
    todo = []
    for r in lst.itertuples():
        code = str(r.Code).zfill(6)
        market = str(getattr(r, "Market", "")).upper()
        if market.startswith("KONEX") or not code.endswith("0"):    # 코넥스·우선주(코드 끝이 0이 아님) 제외
            continue
        if "스팩" in str(r.Name):
            continue
        todo.append((code, r.Name, "KOSDAQ" if market.startswith("KOSDAQ") else "KOSPI"))
    print(f"검사할 종목: {len(todo):,}개")

    hits, crossed, skipped, failed = [], 0, 0, 0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(check, c, n, mk, idx): c for c, n, mk in todo}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                kind, res = f.result()
                skipped += kind == "skip"
                if res:
                    hits.append(res)
            except Exception as e:
                failed += 1
                print(f"실패 {futs[f]}: {e}")
            if i % 300 == 0:
                print(f"  {i:,}/{len(todo):,} 진행 중… 후보 {len(hits)}개")

    # 거래량이 많이 늘어난 순서로 (없는 값은 맨 뒤)
    hits.sort(key=lambda r: -(r["거래량배수"] or 0))
    # 화면에 보여줄 후보만, 눌렀을 때 나올 차트·상세 자료를 붙입니다 (관심 종목과 같은 계산)
    for r in hits[:KEEP]:
        try:
            r["상세"] = analyze.analyze_one(r["이름"], r["코드"], r["시장"], idx[r["시장"]])
        except Exception as e:                 # 한 종목이 실패해도 나머지는 계속
            print(f"상세 자료 실패 {r['이름']}: {e}")

    out = {"기준시각": datetime.now(analyze.KST).isoformat(timespec="minutes"),
           "살펴본종목": len(todo) - skipped - failed, "건너뜀": skipped, "실패": failed,
           "기준": {"월봉10선방향봉수": analyze.M_SLOPE, "월봉일수": analyze.MONTH_DAYS, "월봉선": analyze.M_N, "최소거래대금억": MIN_AMOUNT / 1e8, "최소거래량배수": MIN_VOL_RATIO, "최대10선이격%": MAX_M10_GAP_PCT, "주봉선": WEEK_MA},
           "후보": hits[:KEEP]}
    with open("screen.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n후보 {len(hits)}개 (화면에는 {min(len(hits), KEEP)}개) / 살펴본 종목 {out['살펴본종목']:,}개 / 실패 {failed}개")
    for r in hits[:15]:
        print(f"{r['이름']:<12} 10선대비 {r['월봉10선대비%']:+.1f}% | 시장보다 {r['시장이김30일']:+.1f}%p | 거래량 {r['거래량배수']}배")


if __name__ == "__main__":
    main()
