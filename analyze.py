# 버전: 20261201-07 (주봉 = 분석 시점부터 거꾸로 5거래일씩 묶은 '1주')
# 하는 일: watchlist.csv의 관심 종목마다
#          ① 주봉 40선 돌파 ② 거래량 급증 ③ 시장(지수) 대비 강도 ④ 월봉 10선을 계산해서
#          화면(로그)에 보여주고 results.json 파일로 저장합니다.
import json                                   # 결과를 파일로 저장하는 도구
from datetime import date, datetime, timedelta, timezone
import numpy as np                            # 숫자 계산 도구 (pandas와 함께 설치됨)
import pandas as pd                           # 표 계산 도구 (FinanceDataReader 설치 때 같이 설치됨)
import FinanceDataReader as fdr               # 주식 시세를 가져오는 도구

# ===== 판정 기준 (웹 분석기와 같게 맞춤) =====
W_N = 40      # 주봉 이동평균 기간(주)
M_N = 10      # 월봉 이동평균 기간(개월)
V_X = 2.0     # 거래량 급증 기준: 평소의 몇 배 이상
V_K = 4       # '평소'로 볼 직전 기간(주)
WEEK = 5      # 1주 = 5거래일
CHART_N = 60  # 차트에 그릴 주 수 (약 1년 2개월)
INDEX = {"KOSPI": "KS11", "KOSDAQ": "KQ11"}   # 시장 이름 → 지수 코드
KST = timezone(timedelta(hours=9))            # 한국 시간

start = (date.today() - timedelta(days=730)).isoformat()   # 약 2년 전부터: 40주선 계산 40주 + 차트 60주


def to_weeks(df):
    """분석 시점(마지막 거래일)부터 거꾸로 5거래일씩 묶어서 '1주' 봉을 만듭니다.
    예) 화요일에 분석하면: 지난주 수~이번 주 화 = 최근 1주, 그 앞 5거래일 = 그 전 주 …
    종가 = 그 5일 중 마지막 날 종가, 거래량 = 5일 합계, 날짜 = 마지막 날"""
    n = len(df)
    block = (n - 1 - np.arange(n)) // WEEK        # 마지막 날이 0번 묶음, 그 앞 5일이 1번 묶음 …
    g = df.assign(날짜=df.index).groupby(block)
    bars = pd.DataFrame({"close": g["Close"].last(),
                         "vol": g["Volume"].sum(),
                         "days": g["Close"].count(),
                         "date": g["날짜"].max()})
    bars = bars[bars["days"] == WEEK]             # 맨 앞의 5일이 안 되는 묶음은 버림
    return bars.set_index(bars["date"]).sort_index()   # 날짜 순서(과거 → 최근)로 정렬


def to_bars(df, rule):
    """일별 시세를 월봉('ME': 월말까지 한 달)으로 묶습니다. (주봉은 위의 to_weeks를 씁니다)
    종가 = 그 기간 마지막 날 종가, 거래량 = 합계, 일수 = 거래한 날 수,
    날짜 = 그 기간에 실제로 거래한 마지막 날 (이번 주라면 분석한 날)"""
    g = df.assign(날짜=df.index).resample(rule)
    bars = pd.DataFrame({"close": g["Close"].last(),
                         "vol": g["Volume"].sum(),
                         "days": g["Close"].count(),
                         "date": g["날짜"].max()})
    return bars[bars["days"] > 0]             # 거래가 없던 주(긴 연휴)는 뺍니다


def state(bars, n):
    """이동평균선(최근 n개 종가 평균)과 마지막 두 봉의 위치로 상태를 판정합니다."""
    ma = bars["close"].rolling(n).mean()      # 이동평균선
    if len(bars) < n + 1 or pd.isna(ma.iloc[-2]):
        return "자료 부족", ma
    up = bars["close"].iloc[-1] > ma.iloc[-1]          # 이번 봉이 선 위인가
    prev_up = bars["close"].iloc[-2] > ma.iloc[-2]     # 지난 봉이 선 위였나
    if up and not prev_up:
        return "새로 돌파", ma
    if up:
        return "선 위 유지", ma
    if prev_up:
        return "이번에 이탈", ma
    return "선 아래", ma


def analyze_one(name, code, market, idx_daily):
    """종목 하나를 분석해서 결과를 사전(dict)으로 돌려줍니다."""
    df = fdr.DataReader(code, start)          # 일별 시세
    w = to_weeks(df)                          # 주봉 (분석 시점 기준 5거래일씩)
    m = to_bars(df, "ME")                     # 월봉
    w_state, w_ma = state(w, W_N)
    m_state, _ = state(m, M_N)

    close, ma = w["close"].iloc[-1], w_ma.iloc[-1]
    dist = (close / ma - 1) * 100 if pd.notna(ma) else None     # 40선과 몇 % 떨어졌나

    # 거래량 배수: 이번 주 '하루 평균' ÷ 직전 4주 '하루 평균' (주 중간에도 공정하게 비교)
    per_day = w["vol"] / w["days"]
    base = per_day.iloc[-1 - V_K:-1].mean()
    v_ratio = per_day.iloc[-1] / base if base > 0 else None

    # 최근 8주 동안 40선을 몇 번 오르내렸나 (많으면 가짜 돌파 위험)
    above = (w["close"] > w_ma)[w_ma.notna()].iloc[-9:]
    crosses = int((above != above.shift()).iloc[1:].sum())

    # 시장 대비 강도: 13주·26주 동안 '종목 수익률 - 지수 수익률'
    rel = {}
    if idx_daily is not None:
        # 종목의 각 '주 마지막 날'의 지수 종가를 가져와 나란히 놓기
        both = pd.DataFrame({"s": w["close"],
                             "i": idx_daily["Close"].reindex(w.index, method="ffill")}).dropna()
        for n in (13, 26):
            if len(both) > n:
                sr = (both["s"].iloc[-1] / both["s"].iloc[-1 - n] - 1) * 100
                ir = (both["i"].iloc[-1] / both["i"].iloc[-1 - n] - 1) * 100
                rel[f"{n}주"] = round(float(sr - ir), 1)   # float(): 파일 저장이 되는 보통 숫자로

    # 차트용 자료: 최근 60주의 종가·40선·거래량·같은 주 지수 (빈 값은 None)
    t = w.iloc[-CHART_N:]
    ix = idx_daily["Close"].reindex(t.index, method="ffill") if idx_daily is not None else pd.Series(index=t.index, dtype=float)
    num = lambda v, k=1: None if pd.isna(v) else round(float(v), k)
    chart = {
        "주": [str(d.date()) for d in t["date"]],          # 주마다 실제 마지막 거래일
        "종가": [num(v) for v in t["close"]],
        "40선": [num(v) for v in w_ma.iloc[-CHART_N:]],
        "거래량": [int(v) for v in t["vol"]],
        "지수": [num(v, 2) for v in ix],
    }

    return {
        "이름": name, "코드": code, "시장": market,
        "주": str(w["date"].iloc[-1].date()), "이번주_거래일": int(w["days"].iloc[-1]),   # 분석 시점(마지막 거래일)
        "종가": float(close), "40선": round(float(ma), 1) if pd.notna(ma) else None,
        "40선대비%": round(float(dist), 1) if dist is not None else None,
        "주봉상태": w_state,
        "거래량배수": round(float(v_ratio), 2) if v_ratio else None,
        "8주교차": crosses,
        "시장대비%p": rel,
        "월봉10선": m_state,
        # 선생님 기준: 40선을 막 돌파 + 거래량 2배 이상
        "차트": chart,
        "조건충족": bool(w_state == "새로 돌파" and v_ratio is not None and v_ratio >= V_X),  # bool(): 참/거짓을 보통 값으로
    }


def load_watchlist():
    """watchlist.csv에서 종목코드만 골라내고, 이름과 시장(코스피/코스닥)은 자동으로 찾습니다.
    한 줄에 코드 하나. 예전 형식(이름,코드,시장)으로 적어도 코드만 찾아 씁니다."""
    # header=None: 첫 줄도 자료로 읽기 / dtype=str: 005930의 앞 0이 사라지지 않게
    raw = pd.read_csv("watchlist.csv", dtype=str, header=None).fillna("")
    codes = []
    for _, row in raw.iterrows():
        for v in row:                       # 한 줄의 칸을 왼쪽부터 보면서
            v = str(v).strip()
            if v.isdigit():                 # 숫자로만 된 칸 = 종목코드 ('코드' 같은 제목줄은 건너뜀)
                codes.append(v.zfill(6))    # 5930 → 005930 (6자리로 맞춤)
                break
    codes = list(dict.fromkeys(codes))      # 같은 코드를 두 번 적었으면 하나만 (순서는 그대로)

    # 상장 종목 전체 목록을 받아서 코드 → (이름, 시장) 표 만들기
    info = {}
    try:
        lst = fdr.StockListing("KRX")
        for r in lst.itertuples():
            market = str(getattr(r, "Market", "")).upper()
            info[str(r.Code).zfill(6)] = (r.Name, "KOSDAQ" if market.startswith("KOSDAQ") else "KOSPI")
        print(f"상장 종목 목록 받기 성공: {len(info):,}개")
    except Exception as e:
        print(f"주의: 상장 종목 목록을 못 받았습니다 ({e}). 이름 대신 코드로 표시하고 코스피와 비교합니다.")

    rows = []
    for c in codes:
        if info and c not in info:
            print(f"주의 {c}: 상장 종목 목록에 없는 번호입니다. 번호를 확인해 주세요. (ETF는 목록에 없을 수 있음)")
        name, market = info.get(c, (c, "KOSPI"))
        rows.append({"이름": name, "코드": c, "시장": market})
    return rows


def main():
    watch = load_watchlist()                  # 관심 종목: [{"이름","코드","시장"}, ...]

    # 지수는 시장별로 한 번만 받아 둡니다
    idx = {}
    for mk, icode in INDEX.items():
        try:
            idx[mk] = fdr.DataReader(icode, start).sort_index()   # 지수 일별 시세 (주 마지막 날에 맞춰 씀)
        except Exception as e:
            print(f"지수 {mk} 받기 실패: {e}")
            idx[mk] = None

    results = []
    for row in watch:
        try:
            results.append(analyze_one(row["이름"], row["코드"], row["시장"], idx.get(row["시장"])))
        except Exception as e:                # 한 종목이 실패해도 나머지는 계속
            print(f"실패 {row['이름']}: {e}")

    # 조건 충족 종목을 맨 위로, 그다음은 40선 대비 위치 순서
    results.sort(key=lambda r: (not r["조건충족"], -(r["40선대비%"] or -999)))

    # 로그 화면에 보기 좋게 출력
    print(f"\n기준 시각: {datetime.now(KST):%Y-%m-%d %H:%M} (한국)\n")
    for r in results:
        mark = "★조건충족" if r["조건충족"] else r["주봉상태"]
        rel13 = r["시장대비%p"].get("13주")
        print(f"{r['이름']:<10} {mark:<8} 40선대비 {r['40선대비%']}% | 거래량 {r['거래량배수']}배 | "
              f"8주교차 {r['8주교차']}회 | 시장대비13주 {rel13}%p | 월봉10선 {r['월봉10선']}")

    # 파일로 저장 (ensure_ascii=False: 한글이 깨지지 않게)
    out = {"기준시각": datetime.now(KST).isoformat(timespec="minutes"),
           "기준": {"주봉선": W_N, "월봉선": M_N, "거래량배수": V_X}, "종목": results}
    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nresults.json 저장 완료 ({len(results)}종목)")


if __name__ == "__main__":
    main()
