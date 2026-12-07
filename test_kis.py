# 버전: 20261207-01
# 하는 일: 한국투자증권(KIS)에 접속이 되는지 '딱 한 번' 시험합니다.
#   ① 접속 열쇠(토큰)를 받아 보고
#   ② 오늘 거래대금 상위 종목 10개를 받아 봅니다.
#   성공하면 화면(로그)에 결과가 나오고, 실패하면 이유가 나옵니다.
# 지키는 것: 앱 키·앱 시크릿 값은 화면에 절대 찍지 않습니다. (공개 저장소라서 로그도 누구나 볼 수 있음)
import os                      # 깃허브 비밀 보관함의 값을 읽는 도구
import sys                     # 프로그램을 끝낼 때 쓰는 도구
import requests                # 인터넷에 요청을 보내는 도구

BASE = "https://openapi.koreainvestment.com:9443"   # 실전 서버 주소 (시세 조회용)

APP_KEY = os.getenv("KIS_APP_KEY")          # 비밀 보관함에서 온 앱 키 (아이디 같은 것)
APP_SECRET = os.getenv("KIS_APP_SECRET")    # 비밀 보관함에서 온 앱 시크릿 (비밀번호 같은 것)

if not (APP_KEY and APP_SECRET):            # 둘 중 하나라도 없으면 여기서 멈춤
    print("실패: 비밀 보관함에 KIS_APP_KEY 또는 KIS_APP_SECRET 이 없습니다.")
    sys.exit(1)

# ---------- ① 접속 열쇠(토큰) 받기 ----------
r = requests.post(f"{BASE}/oauth2/tokenP",
                  json={"grant_type": "client_credentials", "appkey": APP_KEY, "appsecret": APP_SECRET},
                  timeout=30)
print(f"① 토큰 요청 결과 코드: {r.status_code}")      # 200 이면 성공
if r.status_code != 200:
    # 실패 이유만 보여 줍니다 (키 값은 보여 주지 않음)
    print("실패 이유:", r.text[:300])
    sys.exit(1)
token = r.json().get("access_token")
if not token:
    print("실패: 응답에 토큰이 없습니다.", r.text[:300])
    sys.exit(1)
print("① 토큰 받기 성공 (토큰 값은 숨깁니다)")

# ---------- ② 오늘 거래대금 상위 종목 받기 ----------
headers = {
    "content-type": "application/json; charset=utf-8",
    "authorization": f"Bearer {token}",
    "appkey": APP_KEY,
    "appsecret": APP_SECRET,
    "tr_id": "FHPST01710000",          # '거래량 순위' 조회용 번호
    "custtype": "P",                   # 개인
}
params = {
    "FID_COND_MRKT_DIV_CODE": "J",     # 주식 시장
    "FID_COND_SCR_DIV_CODE": "20171",  # 화면 번호 (순위)
    "FID_INPUT_ISCD": "0000",          # 전체 종목
    "FID_DIV_CLS_CODE": "0",           # 전체 (주식·ETF 구분 없이)
    "FID_BLNG_CLS_CODE": "3",          # 3 = 거래금액 순으로 정렬
    "FID_TRGT_CLS_CODE": "111111111",
    "FID_TRGT_EXLS_CLS_CODE": "0000000000",
    "FID_INPUT_PRICE_1": "",
    "FID_INPUT_PRICE_2": "",
    "FID_VOL_CNT": "",
    "FID_INPUT_DATE_1": "",
}
r = requests.get(f"{BASE}/uapi/domestic-stock/v1/quotations/volume-rank",
                 headers=headers, params=params, timeout=30)
print(f"② 순위 요청 결과 코드: {r.status_code}")
if r.status_code != 200:
    print("실패 이유:", r.text[:300])
    sys.exit(1)
data = r.json()
print("② 응답 메시지:", data.get("msg1"))          # 'Success' 비슷한 글이 나오면 정상
rows = data.get("output") or []
print(f"② 받은 종목 수: {len(rows)}")
for x in rows[:10]:                                 # 위에서 10개만 보여 줌
    print(f"  {x.get('data_rank')}위 {x.get('hts_kor_isnm')} ({x.get('mksc_shrn_iscd')}) "
          f"현재가 {x.get('stck_prpr')} 거래대금 {x.get('acml_tr_pbmn')}")
print("시험 끝: 위 목록이 보이면 성공입니다.")
