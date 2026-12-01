# 버전: 20261201-01
# 하는 일: 깃허브 컴퓨터(해외)에서 한국 주식 시세를 받을 수 있는지 시험합니다.
import FinanceDataReader as fdr          # 주식 시세를 가져오는 무료 도구
from datetime import date, timedelta     # 날짜 계산 도구

start = (date.today() - timedelta(days=400)).isoformat()   # 약 1년 1개월 전 날짜

tests = {                       # 시험할 대상: 이름 → 코드
    "삼성전자": "005930",
    "엑스게이트": "356680",
    "코스피 지수": "KS11",
    "코스닥 지수": "KQ11",
}

for name, code in tests.items():           # 하나씩 차례로 시험
    try:
        df = fdr.DataReader(code, start)    # 시세 받기 (날짜별 표)
        last = df.iloc[-1]                  # 가장 최근 날 한 줄
        print(f"성공 {name}: {len(df)}일치, 마지막 {df.index[-1].date()} 종가 {last['Close']:,.2f}")
    except Exception as e:                  # 실패하면 이유를 보여줌
        print(f"실패 {name}: {e}")
