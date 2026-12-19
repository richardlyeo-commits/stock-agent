# 버전: 20261219-04 (차트에 과거 살·팔 신호 표시용 '신호' 칸 추가) / 20261219-03 (살 신호·팔 신호 추가: 시험기와 같은 규칙) / 20261219-02 (make_chart 에도 소수점 자리수 nd 옵션 추가) / 20261219-01 (evaluate 에 소수점 자리수 nd 옵션 추가 — 미국 달러용, 기본값은 예전과 동일) / 20261208-01 (④ 과열 아님 조건 추가: 점수 0~4, 만점 4) / 20261207-03 (종목별 차트 자료 top30_charts.json 추가) / 20261207-02 (날짜별 점검 기록 data/top30/screen_날짜.json 도 저장 → 화면에서 날짜를 골라 볼 수 있음)
# 하는 일: data/top30/latest.json (거래대금 상위 30 개별 주식)의 종목마다
#          ① 추세   : 종가가 주봉 45선 위 + 45선이 내려가지 않음
#          ② 시장이김: 최근 26주 수익률이 시장(코스피/코스닥 지수)보다 높음
#          ③ 거래대금 폭발: 최근 4주 평균 거래대금 ÷ 그 전 26주 평균 ≥ 2.0
#          ④ 과열 아님: 종가가 45선보다 15% 넘게 위가 아님 (이미 폭등한 종목 걸러내기)
#          을 계산해서 top30_screen.json 으로 저장합니다. (화면: top30.html)
#          (예전 20261207 버전은 ④가 없는 0~3점이었음 → 결과 파일에 '만점' 값을 적어 구분)
# 주의: 이것은 판단 근거를 보여 주는 도구이고, 사라/팔아라는 뜻이 아닙니다.
#       거래대금은 (종가 × 거래량)으로 근사한 값입니다. (무료 시세 도구에 거래대금이 따로 없음)
import json                                   # 결과를 파일로 저장하는 도구
import os                                     # 파일 존재 확인 도구
import re                                     # 글자 패턴 찾기 도구
import sys                                    # 프로그램을 끝낼 때 쓰는 도구
import time                                   # 잠깐 쉬는 도구 (사이트에 부담을 덜 주려고)
from datetime import date, datetime, timedelta, timezone
import numpy as np                            # 숫자 계산 도구
import pandas as pd                           # 표 계산 도구
import FinanceDataReader as fdr               # 주식 시세를 가져오는 무료 도구

# ===== 판정 기준 (여기 숫자만 바꾸면 됩니다) =====
MA_WEEKS = 45          # 이동평균 기간(주). 45주 ≈ 월봉 10선
SLOPE_LOOKBACK = 4     # 45선 방향을 '몇 주 전'과 비교할까
SLOPE_TOL = 0.98       # 0.98 = 4주 전보다 2%까지 내려가도 '내려가지 않음'으로 봐줌
RS_WEEKS = 26          # 시장과 비교할 기간(주) ≈ 6개월
VOL_RECENT = 4         # '최근' 거래대금을 몇 주 평균으로 볼까
VOL_BASE = 26          # 비교할 '그 전' 기간(주)
VOL_MIN = 2.0          # 폭발 기준: 그 전의 몇 배 이상
CHASE_WARN = 1.15      # 45선보다 15% 넘게 위면 '추격 주의' 표시
STOP_LOSS = 0.08       # 손절 기준: 산 가격보다 8% 아래
WEEK = 5               # 1주 = 5거래일 (분석 시점부터 거꾸로 끊음. analyze.py와 같은 방식)
INDEX = {"KOSPI": "KS11", "KOSDAQ": "KQ11"}      # 시장 이름 → 지수 코드
KST = timezone(timedelta(hours=9))               # 한국 시간


def to_weeks(df):
    """일별 시세를 '마지막 거래일부터 거꾸로 5거래일씩' 묶어 주봉으로 만듭니다.
    종가 = 그 5일의 마지막 날 종가, 거래대금 = 5일 합계 (하루 거래대금 = 종가 × 거래량)"""
    n = len(df)
    block = (n - 1 - np.arange(n)) // WEEK                 # 마지막 날이 0번 묶음, 그 앞 5일이 1번 묶음 …
    g = df.assign(날짜=df.index, 대금=df["Close"] * df["Volume"]).groupby(block)
    bars = pd.DataFrame({"close": g["Close"].last(), "tv": g["대금"].sum(),
                         "days": g["Close"].count(), "date": g["날짜"].max()})
    bars = bars[bars["days"] == WEEK]                       # 5일이 안 되는 맨 앞 묶음은 버림
    return bars.set_index(bars["date"]).sort_index()        # 과거 → 최근 순서


def _signal_series(w, ma, idx):
    """주마다 '세 조건(추세·시장이김·거래대금 폭발)이 모두 O인가'(cand)와 '45선 아래 2주 연속인가'(below2)를 돌려줍니다.
    시장 지수(idx)가 없으면 cand 는 None. evaluate(오늘 신호)와 signal_marks(차트에 찍을 과거 신호)가 같이 씁니다."""
    wc = w["close"]
    below2 = ((wc < ma) & (wc.shift(1) < ma.shift(1))).fillna(False).astype(bool)   # 종가가 45선 아래로 2주 연속
    if idx is None:
        return None, below2
    tr_s = (wc > ma) & (ma >= ma.shift(SLOPE_LOOKBACK) * SLOPE_TOL)                  # ① 추세
    ixs = idx["Close"].reindex(w.index, method="ffill")
    rs_s = (wc / wc.shift(RS_WEEKS) - 1) > (ixs / ixs.shift(RS_WEEKS) - 1)           # ② 시장이김
    rec_s = w["tv"].rolling(VOL_RECENT).mean()
    base_s = w["tv"].rolling(VOL_BASE).mean().shift(VOL_RECENT)                      # 그 전 26주 평균
    vo_s = (rec_s / base_s) >= VOL_MIN                                               # ③ 거래대금 폭발
    return (tr_s & rs_s & vo_s).fillna(False).astype(bool), below2


def signal_marks(df, idx):
    """과거 신호 위치: [(날짜, "살"|"팔"), ...]. 살 = 살 신호가 새로 켜진 첫 주, 팔 = 45선 2주 연속 아래가 시작된 첫 주."""
    w = to_weeks(df)
    ma = w["close"].rolling(MA_WEEKS).mean()
    cand, below2 = _signal_series(w, ma, idx)
    marks = []
    if cand is not None:
        on = cand & cand.shift(1, fill_value=False)                                   # 살 신호가 켜진 주
        marks += [(str(d.date()), "살") for d in w.index[on & ~on.shift(1, fill_value=False)]]
    marks += [(str(d.date()), "팔") for d in w.index[below2 & ~below2.shift(1, fill_value=False)]]
    return sorted(marks)


def marks_for(dates, marks):
    """신호 날짜를 차트의 몇 번째 봉인지로 바꿉니다: [[봉번호, "살"|"팔"], ...]. 일봉은 같은 날, 월봉은 그 날이 들어 있는 봉."""
    out = []
    for md, kind in marks:
        if not dates or md < dates[0]:
            continue                                      # 이 차트가 다루는 기간보다 앞선 신호는 건너뜀
        k = next((i for i, d in enumerate(dates) if d >= md), None)
        if k is not None:
            out.append([k, kind])
    return out


def evaluate(df, idx, nd=0):
    """종목 하나의 일별 시세(df)와 시장 지수(idx)로 조건을 계산합니다. 자료가 모자라면 None.
    nd: 가격을 소수점 몇째 자리까지 보여 줄지. 0이면 정수(한국 원화), 미국 달러는 2를 넘겨 줍니다."""
    rd = (lambda x: round(x, nd)) if nd else round         # 가격 반올림 방법 (nd=0이면 예전과 똑같이 정수)
    w = to_weeks(df)
    if len(w) < max(MA_WEEKS + SLOPE_LOOKBACK, VOL_RECENT + VOL_BASE, RS_WEEKS + 1):
        return None                                         # 주 수가 모자라 계산할 수 없음
    ma = w["close"].rolling(MA_WEEKS).mean()                # 45주 이동평균
    close, ma_now = float(w["close"].iloc[-1]), float(ma.iloc[-1])
    gap = close / ma_now                                    # 종가 ÷ 45선 (1.10 = 45선보다 10% 위)
    ma_before = float(ma.iloc[-1 - SLOPE_LOOKBACK])
    trend = bool(close > ma_now and ma_now >= ma_before * SLOPE_TOL)   # ① 추세

    ret = close / float(w["close"].iloc[-1 - RS_WEEKS]) - 1            # 최근 26주 내 수익률
    rs, mret = None, None
    if idx is not None:                                     # ② 시장이김
        ix = idx["Close"].reindex(w.index, method="ffill")
        mret = float(ix.iloc[-1] / ix.iloc[-1 - RS_WEEKS] - 1)
        rs = bool(ret > mret)

    recent = float(w["tv"].iloc[-VOL_RECENT:].mean())                  # 최근 4주 평균 거래대금
    base = float(w["tv"].iloc[-VOL_RECENT - VOL_BASE:-VOL_RECENT].mean())   # 그 전 26주 평균
    ratio = recent / base if base > 0 else None
    vol = bool(ratio is not None and ratio >= VOL_MIN)                 # ③ 거래대금 폭발

    # ===== 살 신호 / 팔 신호 (주봉 45선 신호 시험기와 같은 규칙) =====
    # 살 신호 = 추세·시장이김·거래대금 폭발이 '2주 연속' 모두 O (추격금지는 신호에 안 씀, 표시만)
    # 팔 신호 = 종가가 45선 아래로 2주 연속 (손절 -8%는 실제 산 값을 몰라서 여기서는 못 셈)
    buy_sig, buy_new = None, None
    cand, _ = _signal_series(w, ma, idx)                                             # 주마다 세 조건이 모두 O인지
    if cand is not None:
        buy_sig = bool(cand.iloc[-1] and cand.iloc[-2])                              # 2주 연속이면 살 신호
        buy_new = bool(buy_sig and not cand.iloc[-3])                                # 이번 주에 처음 켜졌나
    sell_sig = bool((w["close"].iloc[-2:] < ma.iloc[-2:]).all())

    return {
        "살신호": buy_sig, "살신호첫주": buy_new, "팔신호": sell_sig,
        "주봉기준일": str(w["date"].iloc[-1].date()),
        "주봉종가": rd(close), "45선": rd(ma_now), "45선대비%": round((gap - 1) * 100, 1),
        "추세": trend, "시장이김": rs, "거래대금폭발": vol,
        "수익률26주%": round(ret * 100, 1), "시장26주%": None if mret is None else round(mret * 100, 1),
        "거래대금배수": None if ratio is None else round(ratio, 2),
        "과열아님": bool(gap <= CHASE_WARN),                  # ④ 45선보다 15% 넘게 위가 아니면 O
        "점수": int(trend) + int(bool(rs)) + int(vol) + int(gap <= CHASE_WARN),   # 네 조건 중 O의 개수 (0~4)
        "추격주의": bool(gap > CHASE_WARN),
        "손절가": rd(close * (1 - STOP_LOSS)),             # 산 가격이 주봉 종가라면 -8% 가격
        "45선_2주연속아래": bool((w["close"].iloc[-2:] < ma.iloc[-2:]).all()),   # 팔 신호 참고
    }


def make_chart(df, nd=1, idx=None):
    """차트용 자료: 일봉(최근 120일, 20일선) · 주봉(최근 60주, 45선) · 월봉(30일봉 최근 24개, 10선).
    메인 화면(관심종목)의 차트와 같은 모양입니다. 시가·고가·저가·종가·이동평균·거래량을 담습니다.
    nd: 가격을 소수점 몇째 자리까지 저장할지 (한국 원화 1, 미국 달러 2).
    idx: 시장 지수 일별 시세(있으면 과거 '살 신호'도 계산해서 차트에 표시)."""
    num = lambda v: None if pd.isna(v) else round(float(v), nd)       # 빈 값은 None, 나머지는 소수 nd자리

    def pack(bars, n_last, n_ma, name):
        ma = bars["close"].rolling(n_ma).mean()                       # 이동평균선
        b = bars.iloc[-n_last:]
        return {"날짜": [str(d.date()) for d in b.index], "시가": [num(v) for v in b["open"]],
                "고가": [num(v) for v in b["high"]], "저가": [num(v) for v in b["low"]],
                "종가": [num(v) for v in b["close"]], "이평": [num(v) for v in ma.iloc[-n_last:]],
                "거래량": [int(v) for v in b["vol"]], "선이름": name}

    def group(block):                                                 # 묶음 번호대로 봉 하나씩 만들기
        g = df.assign(날짜=df.index).groupby(block)
        bars = pd.DataFrame({"open": g["Open"].first(), "high": g["High"].max(), "low": g["Low"].min(),
                             "close": g["Close"].last(), "vol": g["Volume"].sum(),
                             "days": g["Close"].count(), "date": g["날짜"].max()})
        return bars

    n = len(df)
    w = group((n - 1 - np.arange(n)) // WEEK)                         # 주봉: 마지막 날부터 5거래일씩
    w = w[w["days"] == WEEK].set_index("date").sort_index()
    last = df.index.max()
    mblock = (last - df.index).days // 30                             # 월봉: 달력 30일씩
    m = group(mblock)
    m = m[m.index <= ((last - df.index.min()).days // 30) - 1].set_index("date").sort_index()
    d = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "vol"})
    out = {"주": pack(w, 60, MA_WEEKS, "45주선"), "일": pack(d, 120, 20, "20일선"), "월": pack(m, 24, 10, "월봉10선")}
    try:
        marks = signal_marks(df, idx)                                  # 과거 살·팔 신호 (실패해도 차트는 그대로)
        for k in out:
            out[k]["신호"] = marks_for(out[k]["날짜"], marks)
    except Exception as e:
        print("신호 표시 계산 실패:", e)
    return out


def main():
    path = os.path.join("data", "top30", "latest.json")
    if not os.path.exists(path):
        print("실패: data/top30/latest.json 이 없습니다. 먼저 '거래대금 상위 30 기록'을 실행하세요.")
        sys.exit(1)
    top = json.load(open(path, encoding="utf-8"))
    start = (date.today() - timedelta(days=900)).isoformat()          # 약 2년 반 전부터

    idx = {}
    for mk, icode in INDEX.items():                                   # 지수는 시장마다 한 번만 받음
        try:
            idx[mk] = fdr.DataReader(icode, start).sort_index()
        except Exception as e:
            print(f"지수 {mk} 받기 실패: {e}")
            idx[mk] = None

    out = []
    charts = {}                                                       # 종목코드 → 차트 자료
    for it in top["items"]:
        row = {"순위": it["rank"], "이름": it["name"], "코드": it["code"], "시장": it["market"],
               "현재가": it["price"], "오늘등락%": it["change_rate"], "오늘거래대금_억": it["trading_value_eok"]}
        try:
            df = fdr.DataReader(it["code"], start).sort_index()
            res = evaluate(df, idx.get(it["market"]))
            row.update(res if res else {"자료부족": True})
            try:
                charts[it["code"]] = make_chart(df, idx=idx.get(it["market"]))                   # 차트 자료 (실패해도 점검 결과는 유지)
            except Exception as e:
                print(f"차트 자료 실패 {it['name']}: {e}")
        except Exception as e:                                        # 한 종목이 실패해도 나머지는 계속
            print(f"실패 {it['name']}: {e}")
            row["오류"] = str(e)[:100]
        out.append(row)
        time.sleep(0.3)

    ok = [r for r in out if "점수" in r]
    ok.sort(key=lambda r: (-r["점수"], r["순위"]))
    for r in ok:
        mark = lambda b: "O" if b else ("X" if b is False else "-")
        print(f"{r['이름']:<10} 점수 {r['점수']} 추세 {mark(r['추세'])} 시장이김 {mark(r['시장이김'])} "
              f"거래대금 {mark(r['거래대금폭발'])}({r['거래대금배수']}배) 45선대비 {r['45선대비%']:+.1f}%"
              f"{' 추격주의' if r['추격주의'] else ''}")
    print(f"계산 {len(ok)}개 / 자료 부족·오류 {len(out) - len(ok)}개 / 네 조건 모두 O: {sum(r['점수'] == 4 for r in ok)}개")
    if len(ok) < len(out) // 2:                                       # 절반 넘게 실패하면 이상한 것 → 저장 안 함
        print("실패: 계산된 종목이 너무 적어 저장하지 않습니다.")
        sys.exit(1)

    result = {"만점": 4, "기록기준일": top["date"], "계산시각": datetime.now(KST).isoformat(timespec="minutes"),
              "기준": {"이동평균주": MA_WEEKS, "방향허용": SLOPE_TOL, "시장비교주": RS_WEEKS,
                       "거래대금비교": f"최근 {VOL_RECENT}주 평균 ÷ 그 전 {VOL_BASE}주 평균 ≥ {VOL_MIN}",
                       "과열아님": f"45선보다 {round((CHASE_WARN - 1) * 100)}% 이하", "추격주의": f"45선보다 {round((CHASE_WARN - 1) * 100)}% 초과", "손절": f"-{round(STOP_LOSS * 100)}%"},
              "종목": out}
    with open("top30_screen.json", "w", encoding="utf-8") as f:          # 가장 최근 결과 (화면의 기본값)
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open("top30_charts.json", "w", encoding="utf-8") as f:          # 종목별 차트 자료 (가장 최근 것 하나만 보관)
        json.dump({"계산시각": result["계산시각"], "차트": charts}, f, ensure_ascii=False, separators=(",", ":"))
    out_dir = os.path.join("data", "top30")
    with open(os.path.join(out_dir, f"screen_{top['date']}.json"), "w", encoding="utf-8") as f:   # 날짜별 기록
        json.dump(result, f, ensure_ascii=False, indent=1)
    # 화면의 '날짜 고르기'에 쓸 목록: screen_2026-12-07.json 같은 파일의 날짜를 모아 최근 날짜부터 적음
    dates = sorted((m.group(1) for fn in os.listdir(out_dir) if (m := re.match(r"^screen_(\d{4}-\d{2}-\d{2})\.json$", fn))),
                   reverse=True)
    with open(os.path.join(out_dir, "screen_index.json"), "w", encoding="utf-8") as f:
        json.dump({"dates": dates}, f, ensure_ascii=False)
    print(f"top30_screen.json 저장 완료 (날짜별 기록 {len(dates)}개: {', '.join(dates[:5])})")


if __name__ == "__main__":
    main()
