# 버전: 20261222-03 (주봉 기준을 40선 → 45선으로 통일) / 20261219-03 (차트에 과거 45선 살·팔 신호 표시) / 20261219-02 (신호45 에 추격주의 추가) / 20261219-01 (45선 살 신호·팔 신호 '신호45' 추가: screen_top30.evaluate 재사용) / 20261206-03 (일봉·월봉 차트 자료 추가 / 이전: 20261205-01 주봉 차트를 봉차트로)
# 하는 일: watchlist.csv의 관심 종목마다
#          ① 주봉 45선 돌파 ② 거래량 급증 ③ 시장(지수) 대비 강도 ④ 월봉 10선을 계산해서
#          화면(로그)에 보여주고 results.json 파일로 저장합니다.
import json                                   # 결과를 파일로 저장하는 도구
from datetime import date, datetime, timedelta, timezone
import numpy as np                            # 숫자 계산 도구 (pandas와 함께 설치됨)
import pandas as pd                           # 표 계산 도구 (FinanceDataReader 설치 때 같이 설치됨)
import FinanceDataReader as fdr               # 주식 시세를 가져오는 도구
from screen_top30 import evaluate, signal_marks, marks_for             # 주봉 45선 신호(살/팔) 계산 함수를 빌려 옴

# ===== 판정 기준 (웹 분석기와 같게 맞춤) =====
W_N = 45      # 주봉 이동평균 기간(주)
M_N = 10      # 월봉 이동평균 기간(30일 봉 10개 = 약 300일)
V_X = 2.0     # 거래량 급증 기준: 평소의 몇 배 이상
V_K = 4       # '평소'로 볼 직전 기간(주)
WEEK = 5      # 1주 = 5거래일
M_SLOPE = 3   # 월봉 10선 방향을 볼 기간(봉): 3봉(약 90일) 전과 비교
MONTH_DAYS = 30   # 1개월 = 분석 시점부터 거꾸로 달력 30일
CHART_N = 60  # 차트에 그릴 주 수 (약 1년 2개월)
RS_N = 52     # 맨스필드 상대강도의 기준 기간(주) = 1년
SLOPE_N = 4   # 45주선 방향을 볼 기간(주): 4주 전과 비교
FLAT = 0.5    # 4주 동안 ±0.5% 안이면 '보합'(거의 평평)으로 봄
INDEX = {"KOSPI": "KS11", "KOSDAQ": "KQ11"}   # 시장 이름 → 지수 코드
KST = timezone(timedelta(hours=9))            # 한국 시간

start = (date.today() - timedelta(days=900)).isoformat()   # 약 2년 반 전부터: 맨스필드 52주 + 차트 60주


def to_weeks(df):
    """분석 시점(마지막 거래일)부터 거꾸로 5거래일씩 묶어서 '1주' 봉을 만듭니다.
    예) 화요일에 분석하면: 지난주 수~이번 주 화 = 최근 1주, 그 앞 5거래일 = 그 전 주 …
    시가 = 첫날 시가, 고가 = 5일 중 가장 높은 값, 저가 = 5일 중 가장 낮은 값,
    종가 = 그 5일 중 마지막 날 종가, 거래량 = 5일 합계, 날짜 = 마지막 날"""
    n = len(df)
    block = (n - 1 - np.arange(n)) // WEEK        # 마지막 날이 0번 묶음, 그 앞 5일이 1번 묶음 …
    g = df.assign(날짜=df.index).groupby(block)
    bars = pd.DataFrame({"open": g["Open"].first(),      # 봉차트용: 그 주 첫날 시가
                         "high": g["High"].max(),        # 그 주 가장 높은 가격
                         "low": g["Low"].min(),          # 그 주 가장 낮은 가격
                         "close": g["Close"].last(),
                         "vol": g["Volume"].sum(),
                         "days": g["Close"].count(),
                         "date": g["날짜"].max()})
    bars = bars[bars["days"] == WEEK]             # 맨 앞의 5일이 안 되는 묶음은 버림
    return bars.set_index(bars["date"]).sort_index()   # 날짜 순서(과거 → 최근)로 정렬


def to_months(df):
    """분석 시점(마지막 거래일)부터 거꾸로 '달력 30일'씩 묶어서 월봉을 만듭니다.
    예) 12월 2일에 분석하면: 11월 3일~12월 2일 = 최근 월봉, 그 앞 30일 = 그 전 월봉 …
    종가 = 그 30일 중 마지막 거래일 종가, 거래량 = 30일 합계, 날짜 = 마지막 거래일"""
    last = df.index.max()
    block = ((last - df.index).days // MONTH_DAYS)        # 0 = 최근 30일, 1 = 그 앞 30일 …
    g = df.assign(날짜=df.index).groupby(block)
    bars = pd.DataFrame({"open": g["Open"].first(),      # 봉차트용: 그 주 첫날 시가
                         "high": g["High"].max(),        # 그 주 가장 높은 가격
                         "low": g["Low"].min(),          # 그 주 가장 낮은 가격
                         "close": g["Close"].last(),
                         "vol": g["Volume"].sum(),
                         "days": g["Close"].count(),
                         "date": g["날짜"].max()})
    # 맨 앞(가장 오래된) 묶음은 30일이 다 안 찼을 수 있으니 버림
    oldest_full = ((last - df.index.min()).days // MONTH_DAYS) - 1
    bars = bars[bars.index <= oldest_full]
    return bars.set_index(bars["date"]).sort_index()      # 날짜 순서(과거 → 최근)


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
    m = to_months(df)                         # 월봉 (30일 단위)
    w_state, w_ma = state(w, W_N)
    m_state, m_ma = state(m, M_N)

    # ===== 월봉 10선 방향: 3봉(약 90일) 전 10선과 비교 → 위로 올라가는 중이면 '상승 추세' =====
    m_slope = None
    if len(m_ma.dropna()) > M_SLOPE:
        m_slope = float((m_ma.iloc[-1] / m_ma.iloc[-1 - M_SLOPE] - 1) * 100)
    m_dir = "자료 부족" if m_slope is None else ("상승" if m_slope > 0 else "하락")

    # ===== 월봉(30일) 기준 시장 대비 =====
    m_gap = None if pd.isna(m_ma.iloc[-1]) else round(float((m["close"].iloc[-1] / m_ma.iloc[-1] - 1) * 100), 1)  # 10선 대비 %
    r30 = float((m["close"].iloc[-1] / m["close"].iloc[-2] - 1) * 100) if len(m) >= 2 else None   # 최근 30일 수익률
    mk30 = None
    if idx_daily is not None and len(m) >= 2:
        ix_m = idx_daily["Close"].reindex(m.index, method="ffill")     # 각 월봉 마지막 날의 지수
        mk30 = float((ix_m.iloc[-1] / ix_m.iloc[-2] - 1) * 100)         # 같은 기간 시장 수익률
    beat30 = None if r30 is None or mk30 is None else round(r30 - mk30, 1)   # 시장보다 몇 %p 더 올랐나

    close, ma = w["close"].iloc[-1], w_ma.iloc[-1]
    dist = (close / ma - 1) * 100 if pd.notna(ma) else None     # 45선과 몇 % 떨어졌나

    # 거래량 배수: 이번 주 '하루 평균' ÷ 직전 4주 '하루 평균' (주 중간에도 공정하게 비교)
    per_day = w["vol"] / w["days"]
    base = per_day.iloc[-1 - V_K:-1].mean()
    v_ratio = per_day.iloc[-1] / base if base > 0 else None

    # 최근 8주 동안 45선을 몇 번 오르내렸나 (많으면 가짜 돌파 위험)
    above = (w["close"] > w_ma)[w_ma.notna()].iloc[-9:]
    crosses = int((above != above.shift()).iloc[1:].sum())

    # ===== 45주선 방향: 4주 전 45주선과 비교 =====
    slope = None
    if len(w_ma.dropna()) > SLOPE_N:
        slope = float((w_ma.iloc[-1] / w_ma.iloc[-1 - SLOPE_N] - 1) * 100)   # 4주 동안 몇 % 변했나
    ma_dir = "자료 부족" if slope is None else ("상승" if slope > FLAT else "하락" if slope < -FLAT else "보합")

    # ===== 맨스필드 상대강도 =====
    # 상대강도 선 = 종목 종가 ÷ 지수 (같은 날짜)
    # 맨스필드 = (상대강도 선 ÷ 최근 52주 상대강도 선 평균 - 1) × 100
    #   0보다 크면: 최근 1년 평균보다 시장 대비 강해진 상태 / 0을 막 넘으면: 강해지기 시작
    mrs = pd.Series(index=w.index, dtype=float)
    rs_high = rs_first = False
    if idx_daily is not None:
        ix_w = idx_daily["Close"].reindex(w.index, method="ffill")    # 각 주 마지막 날의 지수
        rs = w["close"] / ix_w                                       # 상대강도 선
        mrs = (rs / rs.rolling(RS_N).mean() - 1) * 100               # 맨스필드 상대강도
        last52 = rs.iloc[-RS_N:]
        rs_high = bool(rs.iloc[-1] >= last52.max() * 0.999)          # 상대강도 선이 52주 최고 수준
        price_high = bool(w["close"].iloc[-1] >= w["close"].iloc[-RS_N:].max() * 0.999)
        rs_first = rs_high and not price_high                        # 가격보다 상대강도가 먼저 신고가
    m_now = None if pd.isna(mrs.iloc[-1]) else float(mrs.iloc[-1])
    m_prev = None if len(mrs) < 2 or pd.isna(mrs.iloc[-2]) else float(mrs.iloc[-2])
    mrs_state = ("자료 부족" if m_now is None else
               "막 0 위로" if m_now > 0 and m_prev is not None and m_prev <= 0 else
               "0 위" if m_now > 0 else "0 아래")

    # ===== 조건 4가지 (모두 맞아야 '조건 충족') =====
    cond = {
        "새로돌파": w_state == "새로 돌파",
        "거래량": v_ratio is not None and bool(v_ratio >= V_X),
        "45선방향": ma_dir in ("상승", "보합"),
        "맨스필드": m_now is not None and m_now > 0,
    }

    # 차트용 자료: 최근 60주의 종가·45선·거래량·같은 주 지수 (빈 값은 None)
    t = w.iloc[-CHART_N:]
    num = lambda v, k=1: None if pd.isna(v) else round(float(v), k)
    chart = {
        "주": [str(d.date()) for d in t["date"]],          # 주마다 실제 마지막 거래일
        "시가": [num(v) for v in t["open"]],               # 봉차트: 몸통 시작
        "고가": [num(v) for v in t["high"]],               # 봉차트: 위 꼬리 끝
        "저가": [num(v) for v in t["low"]],                # 봉차트: 아래 꼬리 끝
        "종가": [num(v) for v in t["close"]],
        "45선": [num(v) for v in w_ma.iloc[-CHART_N:]],
        "거래량": [int(v) for v in t["vol"]],
        "맨스필드": [num(v, 2) for v in mrs.iloc[-CHART_N:]],
    }
    # 일봉(최근 120거래일, 20일선)과 월봉(30일봉 최근 24개, 10선)도 같은 모양으로 저장
    def pack(bars, ma, n_last, vcol, ma_name):
        b = bars.iloc[-n_last:]
        return {"주": [str(d.date()) for d in b.index], "시가": [num(v) for v in b["open"]], "고가": [num(v) for v in b["high"]],
                "저가": [num(v) for v in b["low"]], "종가": [num(v) for v in b["close"]],
                "45선": [num(v) for v in ma.iloc[-n_last:]], "거래량": [int(v) for v in b[vcol]], "맨스필드": [], "선이름": ma_name}
    d_bars = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "vol"})
    chart["일"] = pack(d_bars, d_bars["close"].rolling(20).mean(), 120, "vol", "20일선")
    chart["월"] = pack(m, m_ma, 24, "vol", "월봉10선")
    chart["선이름"] = "45주선"
    try:                                                                   # 차트에 찍을 과거 45선 살·팔 신호 (실패해도 차트는 그대로)
        marks = signal_marks(df, idx_daily)
        chart["신호"] = marks_for(chart["주"], marks)
        chart["일"]["신호"] = marks_for(chart["일"]["주"], marks)
        chart["월"]["신호"] = marks_for(chart["월"]["주"], marks)
    except Exception as ex:
        print("신호 표시 계산 실패", name, ex)

    # ===== 주봉 45선 신호 (top30 화면과 같은 규칙). 계산이 안 되면 None =====
    sig45 = None
    try:
        e = evaluate(df, idx_daily) if idx_daily is not None else None
        if e:
            sig45 = {"살신호": e["살신호"], "살신호첫주": e["살신호첫주"], "팔신호": e["팔신호"], "45선대비%": e["45선대비%"], "추격주의": e["추격주의"]}
    except Exception as ex:                   # 신호 계산이 실패해도 기존 분석은 그대로 저장
        print("신호45 계산 실패", name, ex)

    return {
        "신호45": sig45,
        "이름": name, "코드": code, "시장": market,
        "주": str(w["date"].iloc[-1].date()), "이번주_거래일": int(w["days"].iloc[-1]),   # 분석 시점(마지막 거래일)
        "종가": float(close), "45선": round(float(ma), 1) if pd.notna(ma) else None,
        "45선대비%": round(float(dist), 1) if dist is not None else None,
        "주봉상태": w_state,
        "거래량배수": round(float(v_ratio), 2) if v_ratio else None,
        "8주교차": crosses,
        "45선방향": ma_dir, "45선기울기%": None if slope is None else round(slope, 2),
        "맨스필드": None if m_now is None else round(m_now, 1), "맨스필드상태": mrs_state,
        "상대강도신고가": rs_high, "상대강도먼저": rs_first,
        "조건": cond,
        "월봉10선": m_state, "월봉10선대비%": m_gap,
        "월봉10선방향": m_dir, "월봉10선기울기%": None if m_slope is None else round(m_slope, 1),
        "30일수익률": None if r30 is None else round(r30, 1), "시장30일": None if mk30 is None else round(mk30, 1),
        "시장이김30일": beat30,   # 30일 수익률 - 시장 수익률 (양수면 시장보다 강함)
        # 선생님 기준: 45선을 막 돌파 + 거래량 2배 이상
        "차트": chart,
        "조건충족": all(cond.values()),         # 4가지 조건이 모두 맞으면 True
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

    # 1) 저장해 둔 종목 정보(stock_info.csv: 코드,이름,시장)를 먼저 읽어 둡니다
    info = {}
    try:
        saved = pd.read_csv("stock_info.csv", dtype=str).fillna("")
        for r in saved.itertuples():
            info[r.코드.zfill(6)] = (r.이름, r.시장)
    except FileNotFoundError:
        pass

    # 2) 상장 종목 전체 목록을 새로 받아서 최신 정보로 덮어쓰기 (실패하면 저장해 둔 정보로 계속)
    try:
        lst = fdr.StockListing("KRX")
        for r in lst.itertuples():
            market = str(getattr(r, "Market", "")).upper()
            info[str(r.Code).zfill(6)] = (r.Name, "KOSDAQ" if market.startswith("KOSDAQ") else "KOSPI")
        print(f"상장 종목 목록 받기 성공: {len(lst):,}개")
    except Exception as e:
        print(f"주의: 상장 종목 목록을 못 받았습니다 ({e}). 저장해 둔 종목 정보(stock_info.csv)를 씁니다.")

    rows = []
    for c in codes:
        if c not in info:
            print(f"주의 {c}: 종목 정보를 찾지 못했습니다. 번호를 확인해 주세요. 이름 대신 번호로 표시하고 코스피와 비교합니다.")
        name, market = info.get(c, (c, "KOSPI"))
        rows.append({"이름": name, "코드": c, "시장": market})

    # 3) 관심 종목의 정보를 stock_info.csv에 저장 (다음에 목록 받기가 실패해도 쓰도록)
    keep = [r for r in rows if r["이름"] != r["코드"]]
    pd.DataFrame(keep, columns=["코드", "이름", "시장"]).to_csv("stock_info.csv", index=False, encoding="utf-8")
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

    # 조건 충족 종목을 맨 위로, 그다음은 45선 대비 위치 순서
    results.sort(key=lambda r: (not r["조건충족"], -(r["45선대비%"] or -999)))

    # 로그 화면에 보기 좋게 출력
    print(f"\n기준 시각: {datetime.now(KST):%Y-%m-%d %H:%M} (한국)\n")
    for r in results:
        mark = "★조건충족" if r["조건충족"] else r["주봉상태"]
        print(f"{r['이름']:<10} {mark:<8} 45선대비 {r['45선대비%']}% | 거래량 {r['거래량배수']}배 | "
              f"45선 {r['45선방향']} | 맨스필드 {r['맨스필드']} ({r['맨스필드상태']}) | "
              f"8주교차 {r['8주교차']}회 | 월봉10선 {r['월봉10선']}")

    # 파일로 저장 (ensure_ascii=False: 한글이 깨지지 않게)
    out = {"기준시각": datetime.now(KST).isoformat(timespec="minutes"),
           "기준": {"주봉선": W_N, "월봉선": M_N, "거래량배수": V_X, "맨스필드기간": RS_N}, "종목": results}
    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nresults.json 저장 완료 ({len(results)}종목)")


if __name__ == "__main__":
    main()
