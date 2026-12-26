# 버전: 20261226-01 (차트 설명 추가: 설명만 보여 주며 후보를 고르는 조건은 그대로)
# 하는 일: 'E안(월봉 10선 돌파)' 조건에 맞는 종목을 골라 e_screen.json 으로 저장합니다. (화면: e.html)
# 주의: 판단 근거를 보여 주는 도구이며, 사라/팔아라는 뜻이 아닙니다.
#
# 조건 (과거 시험에 쓴 것과 같음, 달력 월봉 기준)
#   0) 시장 필터 : 코스피 월봉 종가가 코스피 10개월 평균 위일 때만 '새로 삼'
#   1) 대상      : 시가총액 상위 200개, 하루 평균 거래대금 10억 원 이상
#   2) 새 돌파   : 지난달 종가는 10선 이하, 이번 달 종가는 10선 위
#   3) 거래대금  : 이번 달 하루 평균이 직전 12개월 평균의 2배 이상
#   4) 10선 방향 : 지난달보다 0.5% 넘게 내려가지 않음
#   5) 시장 대비 : (종목÷지수) 값이 최근 12개월 평균보다 위
#   파는 신호    : 월말 종가가 10선 아래
import json, glob, time
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

# ▼▼ 숫자를 바꿔 보고 싶으면 여기만 고치세요 ▼▼
선개월수 = 10          # 이동평균 개월 수 (월봉 10선)
거래대금배수 = 2.0      # 거래대금이 평소의 몇 배 이상이어야 하는지
대상순위 = 200          # 시가총액 상위 몇 개까지 볼지
최소거래대금 = 1e9      # 하루 평균 거래대금 최소값 (10억 원)
대기범위 = 5.0          # 10선 아래 몇 % 이내면 '돌파 직전 대기'로 볼지
# ▲▲ 여기까지 ▲▲

한국시간 = timezone(timedelta(hours=9))


def 월봉(df):
    """하루 시세를 달력 월 단위로 묶어 '월말 종가'와 '하루 평균 거래대금'을 만듭니다."""
    g = df.groupby(df.index.to_period("M"))
    대금 = (df["Close"].astype(float) * df["Volume"].astype(float)).groupby(df.index.to_period("M")).mean()   # 거래대금은 종가×거래량 어림값
    return pd.DataFrame({"종가": g["Close"].last(), "대금": 대금})


def 판정(m, 지수월, i):
    """월봉 표 m 에서 i번째 달(-1=이번 달, -2=지난달)의 조건을 검사합니다."""
    종가 = m["종가"]
    선 = 종가.rolling(선개월수).mean()
    비교 = 종가 / 지수월.reindex(m.index).ffill()          # 종목÷지수
    강도 = 비교 / 비교.rolling(12).mean() - 1
    평소 = m["대금"].shift(1).rolling(12).mean()           # 직전 12개월의 하루 평균 거래대금
    if pd.isna(선.iloc[i - 1]) or pd.isna(평소.iloc[i]) or pd.isna(강도.iloc[i]):
        return None                                       # 자료가 모자라면 판단하지 않음
    return {
        "새돌파": bool(종가.iloc[i - 1] <= 선.iloc[i - 1] and 종가.iloc[i] > 선.iloc[i]),
        "거래대금": bool(m["대금"].iloc[i] >= 평소.iloc[i] * 거래대금배수),
        "선방향": bool(선.iloc[i] >= 선.iloc[i - 1] * 0.995),
        "시장보다강함": bool(강도.iloc[i] > 0),
        "최소대금": bool(m["대금"].iloc[i] >= 최소거래대금),
        "종가": float(종가.iloc[i]), "선": float(선.iloc[i]),
        "선대비": round(float((종가.iloc[i] / 선.iloc[i] - 1) * 100), 1),
        "대금배수": round(float(m["대금"].iloc[i] / 평소.iloc[i]), 2),
        "강도": round(float(강도.iloc[i] * 100), 1),
    }


def 봉모양(시가, 고가, 저가, 종가):
    """봉 하나의 모양을 말로 바꿉니다. (양봉=오름, 음봉=내림)"""
    길이 = 고가 - 저가                                      # 봉 전체 길이 (꼬리 포함)
    색 = "양봉" if 종가 > 시가 else "음봉" if 종가 < 시가 else "보합"
    if 길이 <= 0:                                           # 값이 한 번도 안 움직인 날
        return {"색": 색, "윗꼬리": 0, "주의": False}
    윗꼬리 = (고가 - max(시가, 종가)) / 길이 * 100          # 윗꼬리가 차지하는 비율(%)
    return {"색": 색, "윗꼬리": int(round(윗꼬리)), "주의": bool(윗꼬리 >= 50)}   # 절반 이상이면 주의


def 차트설명(df):
    """화면에 보여 줄 차트 상태. 후보를 고르는 데에는 쓰지 않습니다."""
    df = df[(df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0)]   # 값이 빠진 날은 버림
    달 = df[df.index.to_period("M") == df.index[-1].to_period("M")]   # 마지막 달의 하루 자료
    # 월봉: 시가=첫날 시가, 고가=가장 높은 값, 저가=가장 낮은 값, 종가=마지막 날 종가
    월 = 봉모양(float(달["Open"].iloc[0]), float(달["High"].max()), float(달["Low"].min()), float(달["Close"].iloc[-1]))
    끝 = df.iloc[-1]
    일 = 봉모양(float(끝["Open"]), float(끝["High"]), float(끝["Low"]), float(끝["Close"]))
    앞20 = df["Volume"].iloc[-21:-1]                        # 마지막 날을 뺀 직전 20일 거래량
    일["거래량배수"] = round(float(끝["Volume"] / 앞20.mean()), 1) if len(앞20) == 20 else None

    위치 = None                                             # 240일 최저=0, 최고=100
    if len(df) >= 240:
        최고, 최저 = float(df["High"].iloc[-240:].max()), float(df["Low"].iloc[-240:].min())
        if 최고 > 최저:
            위치 = int(round((float(끝["Close"]) - 최저) / (최고 - 최저) * 100))

    배열 = None                                             # 일봉 20·60·100일 평균선 순서
    if len(df) >= 100:
        a, b, c = (float(df["Close"].iloc[-k:].mean()) for k in (20, 60, 100))
        배열 = "정배열" if a > b > c else "역배열" if a < b < c else "섞임"
    return {"월봉": 월, "일봉": 일, "위치": 위치, "배열": 배열}


def 대상목록(listing):
    """시가총액 상위 종목을 고릅니다. 목록에 시가총액이 없으면 저장해 둔 시장 자료를 씁니다."""
    lst = listing.copy()
    lst["Code"] = lst["Code"].astype(str).str.zfill(6)
    lst = lst[lst["Code"].str.endswith("0") & ~lst["Name"].astype(str).str.contains("스팩")]   # 우선주·스팩 제외
    lst = lst[~lst["Market"].astype(str).str.upper().str.startswith("KONEX")]
    if "Marcap" in lst and lst["Marcap"].notna().sum() > 500:
        return lst.sort_values("Marcap", ascending=False).head(대상순위), "오늘 시가총액"
    d = pd.read_parquet(sorted(glob.glob("data/market/20*.parquet"))[-1])
    d = d[d["날짜"] == d["날짜"].max()].sort_values("시가총액", ascending=False)
    순서 = [c for c in d["종목코드"] if c in set(lst["Code"])][:대상순위]
    return lst.set_index("Code").loc[순서].reset_index(), f"{d['날짜'].max().date()} 시가총액"


def main():
    import FinanceDataReader as fdr          # 시세를 받는 도구
    import analyze, screen_all               # 이미 있는 파일에서 지수 코드와 종목 목록 함수를 빌림

    시작 = (datetime.now(한국시간) - timedelta(days=1100)).strftime("%Y-%m-%d")   # 약 3년치
    지수 = {mk: 월봉지수(fdr.DataReader(code, 시작)) for mk, code in analyze.INDEX.items()}
    코스피 = 지수["KOSPI"]
    평균 = 코스피.rolling(선개월수).mean()
    시장 = {칸: {"달": str(코스피.index[i]), "코스피": round(float(코스피.iloc[i]), 2),
               "10선": round(float(평균.iloc[i]), 2), "켜짐": bool(코스피.iloc[i] > 평균.iloc[i])}
          for 칸, i in (("지난달", -2), ("이번달", -1))}

    대상, 순위기준 = 대상목록(screen_all.get_listing())
    try:                                     # 모의 보유 종목 (없으면 빈 목록)
        보유표 = pd.read_csv("e_holdings.csv", dtype=str, comment="#").dropna(subset=["종목코드"])
    except Exception as e:
        print("보유 목록 읽기 실패:", e)
        보유표 = pd.DataFrame(columns=["종목코드"])
    보유코드 = [c.strip().zfill(6) for c in 보유표["종목코드"]]

    정보 = {r.Code: (r.Name, "KOSDAQ" if str(r.Market).upper().startswith("KOSDAQ") else "KOSPI")
          for r in 대상.itertuples()}

    def 받기(code):
        for _ in range(3):                   # 일시 오류는 3번까지 다시 시도
            try:
                df = fdr.DataReader(code, 시작)
                df = df[(df["Close"] > 0) & (df["Volume"] > 0)]
                if len(df):
                    return code, df
            except Exception:
                time.sleep(1)
        return code, None

    with ThreadPoolExecutor(8) as ex:
        시세 = dict(ex.map(받기, list(dict.fromkeys(list(정보) + 보유코드))))

    결과 = {"지난달": [], "이번달": []}
    대기 = []                               # 10선 바로 아래에 있는 종목
    실패 = 0
    for code, (이름, mk) in 정보.items():
        if 시세.get(code) is None:
            실패 += 1
            continue
        m = 월봉(시세[code])
        for 칸, i in (("지난달", -2), ("이번달", -1)):
            if len(m) < 14 - i:
                continue
            r = 판정(m, 지수[mk], i)
            if r and all(r[k] for k in ("새돌파", "거래대금", "선방향", "시장보다강함", "최소대금")):
                그때 = 시세[code][시세[code].index.to_period("M") <= m.index[i]]   # 그 달까지의 자료만
                결과[칸].append({"이름": 이름, "코드": code, "시장": mk, **r, "차트": 차트설명(그때)})
            # 이번 달: 아직 10선 아래지만 가깝고, 10선이 눕거나 오르며, 시장보다 강한 종목
            if 칸 == "이번달" and r and -대기범위 <= r["선대비"] <= 0 and r["선방향"] and r["시장보다강함"] and r["최소대금"]:
                대기.append({"이름": 이름, "코드": code, "시장": mk, **r, "차트": 차트설명(시세[code])})
    for 칸 in 결과:
        결과[칸].sort(key=lambda r: -r["강도"])          # 시장보다 강한 순서

    대기.sort(key=lambda r: -r["선대비"])      # 10선에 가까운 순서

    보유 = []
    for code in 보유코드:
        df = 시세.get(code)
        if df is None:
            보유.append({"코드": code, "오류": "시세를 받지 못함"})
            continue
        m = 월봉(df)
        선 = m["종가"].rolling(선개월수).mean()
        보유.append({"이름": 정보.get(code, (code, ""))[0], "코드": code,
                   "종가": float(m["종가"].iloc[-1]), "10선": round(float(선.iloc[-1])),
                   "지난달팔신호": bool(m["종가"].iloc[-2] < 선.iloc[-2]),
                   "이번달10선아래": bool(m["종가"].iloc[-1] < 선.iloc[-1])})

    if 실패 > len(정보) * 0.2:                 # 너무 많이 실패하면 이전 결과를 덮어쓰지 않고 멈춤
        raise SystemExit(f"시세 받기 실패 {실패}개 - 저장하지 않습니다.")
    out = {"버전": "20261226-01", "기준시각": datetime.now(한국시간).isoformat(timespec="minutes"),
           "순위기준": 순위기준, "살펴본종목": len(정보) - 실패, "실패": 실패,
           "시장": 시장, "후보": 결과, "대기": 대기, "보유": 보유}
    with open("e_screen.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("저장 완료 / 지난달 후보", len(결과["지난달"]), "/ 이번달 후보", len(결과["이번달"]), "/ 실패", 실패)


def 월봉지수(df):
    """지수의 월말 종가만 뽑습니다."""
    df = df[df["Close"] > 0]
    return df.groupby(df.index.to_period("M"))["Close"].last()


if __name__ == "__main__":
    main()
