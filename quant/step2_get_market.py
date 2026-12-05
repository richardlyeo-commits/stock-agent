# ==========================================
# 퀀트 2단계-1: 시장 전체 자료 받기
# 버전: 20261205-02
# 바뀐 점: 올해 파일은 이미 있어도 '새로 생긴 거래일만' 이어 받음 (매달 자동 실행용)
# 하는 일: 한 해 동안 '거래일마다' 코스피·코스닥 전 종목의
#          시가·고가·저가·종가·거래량·거래대금·등락률을 받아 파일로 저장
#
# 왜 '날짜별'로 받나?
#   그날 거래된 종목은 나중에 상장폐지됐더라도 모두 들어 있음
#   → 망해서 사라진 종목도 빠지지 않음 (생존 편향 방지)
#
# 쓰는 법:  python quant/step2_get_market.py 2016
#           (연도 하나씩. 이미 받은 해는 건너뜀)
# ==========================================

import os, sys, time                  # 기본 도구 (폴더, 실행 값, 시간)
sys.path.insert(0, os.path.dirname(__file__))   # 같은 폴더의 krx_login.py를 찾게 함
import krx_login                      # 우리가 만든 로그인 시험 도구

# pykrx보다 '먼저' 로그인 시험 (실패하면 여기서 멈춤 — 로그인 없이는 이 자료를 못 받음)
if not krx_login.확인():
    print("로그인 실패로 중단합니다.")
    sys.exit(1)

import pandas as pd                   # 표 계산 도구
from pykrx import stock               # 한국 주가 도구 (로그인 시험 뒤에 불러옴)

연도 = sys.argv[1]                     # 실행할 때 받은 연도 (예: "2016")
저장폴더 = "data/market"
os.makedirs(저장폴더, exist_ok=True)
저장파일 = f"{저장폴더}/{연도}.parquet"   # parquet = 크기가 작은 표 저장 형식

import datetime as _dt
올해 = str(_dt.date.today().year)
기존 = None
if os.path.exists(저장파일):
    if 연도 != 올해:
        print(f"{연도}년은 이미 받았습니다. 건너뜁니다.")
        sys.exit(0)
    기존 = pd.read_parquet(저장파일)                # 올해 파일: 마지막 날짜 뒤만 더 받음
    print(f"{연도}년 기존 자료 마지막 날짜: {기존['날짜'].max().date()}")

# ------------------------------------------
# 1) 지수 받기 (코스피=1001, 코스닥=2001)
#    - 시장과 비교하는 기준이 되고
#    - 코스피가 열린 날 = 거래일 목록으로도 씀
# ------------------------------------------
지수들 = {}
for 이름, 코드 in [("코스피", "1001"), ("코스닥", "2001")]:
    표 = stock.get_index_ohlcv_by_date(f"{연도}0101", f"{연도}1231", 코드)
    지수들[이름] = 표["종가"]
지수표 = pd.DataFrame(지수들)
지수표.index.name = "날짜"
지수표.to_csv(f"{저장폴더}/index_{연도}.csv", encoding="utf-8-sig")
거래일들 = [d.strftime("%Y%m%d") for d in 지수표.index]
if 기존 is not None:                                  # 이미 받은 날은 빼기
    거래일들 = [d for d in 거래일들 if pd.Timestamp(d) > 기존["날짜"].max()]
    if not 거래일들:
        print("새로 받을 거래일이 없습니다.")
        sys.exit(0)
print(f"{연도}년 거래일 수: {len(거래일들)}")


# ------------------------------------------
# 2) 거래일마다 전 종목 받기
# ------------------------------------------
def 하루_받기(날짜, 시장):
    """하루치 한 시장 전 종목. 실패하면 최대 3번까지 다시 시도."""
    for 시도 in range(3):
        try:
            표 = stock.get_market_ohlcv_by_ticker(날짜, market=시장)
            if len(표) > 0:
                return 표
        except Exception as 오류:
            print(f"  {날짜} {시장} 오류({시도+1}번째): {오류}")
        time.sleep(3 * (시도 + 1))     # 잠깐 쉬었다가 다시
    print(f"  ※ {날짜} {시장} 자료를 받지 못했습니다.")
    return None


모음 = []
시작시각 = time.time()
for 순번, 날짜 in enumerate(거래일들, 1):
    for 시장 in ["KOSPI", "KOSDAQ"]:
        표 = 하루_받기(날짜, 시장)
        if 표 is None:
            continue
        표 = 표.reset_index()                    # 종목코드를 일반 칸으로
        표.columns = ["종목코드"] + list(표.columns[1:])
        표.insert(0, "날짜", pd.Timestamp(날짜))
        표.insert(2, "시장", 시장)
        모음.append(표)
        time.sleep(0.3)                          # 거래소 서버에 부담 주지 않게 쉬기
    if 순번 % 20 == 0:                           # 20일마다 진행 상황 출력
        분 = (time.time() - 시작시각) / 60
        print(f"  {순번}/{len(거래일들)}일 완료 ({분:.1f}분 경과)")

전체 = pd.concat(([기존] if 기존 is not None else []) + 모음, ignore_index=True)
전체.to_parquet(저장파일, index=False)

# ------------------------------------------
# 3) 확인용 출력
# ------------------------------------------
print(f"저장 완료: {저장파일}")
print("전체 줄 수:", len(전체))
print("종목 수(한 번이라도 거래된):", 전체["종목코드"].nunique())
print("칸 이름:", list(전체.columns))
print("삼성전자 첫 3일:")
print(전체[전체["종목코드"] == "005930"].head(3).to_string())
