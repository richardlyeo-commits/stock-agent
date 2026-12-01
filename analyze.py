# 버전: 20261201-02 (관심 종목 목록 입력 실수 자동 보정 추가)
# 하는 일: watchlist.csv의 관심 종목마다
#          ① 주봉 40선 돌파 ② 거래량 급증 ③ 시장(지수) 대비 강도 ④ 월봉 10선을 계산해서
#          화면(로그)에 보여주고 results.json 파일로 저장합니다.
import json                                   # 결과를 파일로 저장하는 도구
from datetime import date, datetime, timedelta, timezone
import pandas as pd                           # 표 계산 도구 (FinanceDataReader 설치 때 같이 설치됨)
import FinanceDataReader as fdr               # 주식 시세를 가져오는 도구

# ===== 판정 기준 (웹 분석기와 같게 맞춤) =====
W_N = 40      # 주봉 이동평균 기간(주)
M_N = 10      # 월봉 이동평균 기간(개월)
V_X = 2.0     # 거래량 급증 기준: 평소의 몇 배 이상
V_K = 4       # '평소'로 볼 직전 기간(주)
INDEX = {"KOSPI": "KS11", "KOSDAQ": "KQ11"}   # 시장 이름 → 지수 코드
KST = timezone(timedelta(hours=9))            # 한국 시간

start = (date.today() - timedelta(days=500)).isoformat()   # 40주 + 여유분 (약 16개월 전부터)


def to_bars(df, rule):
    """일별 시세를 주봉('W-FRI': 금요일까지 한 주) 또는 월봉('ME': 월말)으로 묶습니다.
    종가 = 그 기간 마지막 날 종가, 거래량 = 합계, 일수 = 거래한 날 수"""
    g = df.resample(rule)
    bars = pd.DataFrame({"close": g["Close"].last(),
                         "vol": g["Volume"].sum(),
                         "days": g["Close"].count()})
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


def analyze_one(name, code, market, idx_weekly):
    """종목 하나를 분석해서 결과를 사전(dict)으로 돌려줍니다."""
    df = fdr.DataReader(code, start)          # 일별 시세
    w = to_bars(df, "W-FRI")                  # 주봉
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
    if idx_weekly is not None:
        both = pd.concat([w["close"], idx_weekly["close"]], axis=1, join="inner").dropna()
        both.columns = ["s", "i"]
        for n in (13, 26):
            if len(both) > n:
                sr = (both["s"].iloc[-1] / both["s"].iloc[-1 - n] - 1) * 100
                ir = (both["i"].iloc[-1] / both["i"].iloc[-1 - n] - 1) * 100
                rel[f"{n}주"] = round(float(sr - ir), 1)   # float(): 파일 저장이 되는 보통 숫자로

    return {
        "이름": name, "코드": code, "시장": market,
        "주": str(w.index[-1].date()), "이번주_거래일": int(w["days"].iloc[-1]),
        "종가": float(close), "40선": round(float(ma), 1) if pd.notna(ma) else None,
        "40선대비%": round(float(dist), 1) if dist is not None else None,
        "주봉상태": w_state,
        "거래량배수": round(float(v_ratio), 2) if v_ratio else None,
        "8주교차": crosses,
        "시장대비%p": rel,
        "월봉10선": m_state,
        # 선생님 기준: 40선을 막 돌파 + 거래량 2배 이상
        "조건충족": bool(w_state == "새로 돌파" and v_ratio is not None and v_ratio >= V_X),  # bool(): 참/거짓을 보통 값으로
    }


def main():
    # 관심 종목 목록 읽기 (dtype=str: 005930의 앞자리 0이 사라지지 않게)
    watch = pd.read_csv("watchlist.csv", dtype=str).fillna("")

    # 입력 실수 봐주기: 앞뒤 빈칸 지우기, 5930 → 005930, kosdaq → KOSDAQ
    watch["이름"] = watch["이름"].str.strip()
    watch["코드"] = watch["코드"].str.strip().str.zfill(6)
    watch["시장"] = watch["시장"].str.strip().str.upper()
    watch = watch[watch["이름"] != ""]                     # 빈 줄 빼기
    watch = watch.drop_duplicates(subset="코드")           # 같은 종목을 두 번 적었으면 하나만
    for _, row in watch[~watch["시장"].isin(INDEX.keys())].iterrows():
        print(f"주의 {row['이름']}: 시장을 '{row['시장']}'(으)로 적었습니다. KOSPI 또는 KOSDAQ로 적어야 시장 대비를 계산합니다.")

    # 지수는 시장별로 한 번만 받아 둡니다
    idx = {}
    for mk, icode in INDEX.items():
        try:
            idx[mk] = to_bars(fdr.DataReader(icode, start), "W-FRI")
        except Exception as e:
            print(f"지수 {mk} 받기 실패: {e}")
            idx[mk] = None

    results = []
    for _, row in watch.iterrows():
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
