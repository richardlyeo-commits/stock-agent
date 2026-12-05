# ==========================================
# 퀀트 월간 종목 기록 (모의 투자용, 실제 돈 X)
# 버전: 20261205-01
# 하는 일: '퀀트 + 월봉 + 코스피' 규칙으로 오늘 기준 10종목을 골라 파일로 기록
#
# 규칙 (step3_factors.py 의 FILTER=월봉, FACTOR=합친것, UNIVERSE=TOP100 과 같음)
#   대상 : 그날 시가총액 상위 100개, 하루 평균 거래대금 10억 원 이상
#   조건 : 30일 월봉 종가 > 월봉 10선 / 10선이 3봉 전보다 같거나 높음
#          / 최근 30일 수익률 > 코스피
#   점수 : 모멘텀(12개월-1개월) 순위 50% + 저변동성(60일) 순위 50%
#   결과 : 조건 통과 종목 중 점수 상위 10개 (부족하면 그만큼 현금)
#
# 만드는 파일
#   data/picks/YYYY-MM-DD.csv  : 그날 고른 종목 (코드, 이름, 종가, 10선 대비 %, 추격 주의)
#   data/picks/기록.csv         : 매번 고른 종목과 코스피를 한 줄씩 쌓는 장부
# ==========================================

import os, sys, runpy
import pandas as pd

os.makedirs("data/picks", exist_ok=True)

# 1) 가장 최근 거래일을 끝일로 정해서 시험 코드(step3_factors.py)를 그대로 돌림
#    → 시험 때와 똑같은 계산으로 '오늘의 10종목'을 얻기 위함
최근 = pd.read_parquet(sorted(__import__("glob").glob("data/market/20*.parquet"))[-1])["날짜"].max()
os.environ.update({"FACTOR": "합친것", "UNIVERSE": "TOP100", "FILTER": "월봉",
                   "START": (최근 - pd.Timedelta(days=400)).strftime("%Y-%m-%d"),
                   "END": 최근.strftime("%Y-%m-%d")})
g = runpy.run_path("quant/step3_factors.py", run_name="picks")

기준일 = g["점검일들"][-1]
고른것 = g["고르기"](기준일)
월종가, 십선, 수정종가 = g["월종가"], g["십선"], g["수정종가"]
종가표 = g["종가"]

# 2) 종목 이름 (실패하면 비워 둠)
#    pykrx는 불러오는 순간 혼자 로그인을 여러 번 시도하므로, 먼저 한 번만 시험
sys.path.insert(0, "quant")
import krx_login
krx_login.확인()        # 실패하면 로그인 정보가 지워져 pykrx가 다시 시도하지 않음


def 이름(코드):
    try:
        from pykrx import stock
        return stock.get_market_ticker_name(코드)
    except Exception:
        return ""

줄들 = []
for c in 고른것:
    괴리 = (월종가.at[기준일, c] / 십선.at[기준일, c] - 1) * 100   # 10선보다 몇 % 위
    줄들.append({
        "기준일": 기준일.date(), "종목코드": c, "종목명": 이름(c),
        "종가": int(종가표.at[기준일, c]),
        "10선대비%": round(괴리, 1),
        "추격주의": "추격 주의" if 괴리 > 15 else "",          # 지침: 10선보다 15% 넘게 위
        "비중%": 10,
    })
표 = pd.DataFrame(줄들)
표.to_csv(f"data/picks/{기준일.date()}.csv", encoding="utf-8-sig", index=False)

# 3) 장부에 한 줄 추가 (나중에 실제 성적과 비교할 때 씀)
장부파일 = "data/picks/기록.csv"
코스피 = float(g["지수"]["코스피"].loc[:기준일].iloc[-1])
새줄 = pd.DataFrame([{"기준일": 기준일.date(), "코스피": 코스피,
                    "종목수": len(고른것), "현금%": (10 - len(고른것)) * 10,
                    "종목": " ".join(고른것)}])
if os.path.exists(장부파일):
    장부 = pd.read_csv(장부파일, dtype={"종목": str})
    장부 = 장부[장부["기준일"] != str(기준일.date())]            # 같은 날 다시 돌리면 덮어씀
    새줄 = pd.concat([장부, 새줄], ignore_index=True)
새줄.to_csv(장부파일, encoding="utf-8-sig", index=False)

print(f"===== {기준일.date()} 기준 '퀀트+월봉+코스피' 10종목 =====")
print(표.to_string(index=False) if len(표) else "조건을 통과한 종목이 없습니다 (전부 현금).")
print(f"현금 비중: {(10 - len(고른것)) * 10}%  /  코스피: {코스피:.2f}")
