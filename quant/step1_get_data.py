# ==========================================
# 퀀트 1단계: 자료 받기
# 버전: 20261205-01
# 바뀐 점: ① 거래대금 추가  ② 거래정지일(거래량 0) 빼기
#          ③ 거래소 로그인을 '딱 한 번만' 시험하고, 실패하면 이유를 보여 줌
#             (여러 번 틀려서 계정이 잠기는 것을 막기 위함)
# ==========================================

import os                 # 폴더를 만들 때 쓰는 기본 도구
import requests           # 인터넷 사이트에 요청을 보내는 도구
# ※ pykrx는 '불러오는 순간' 혼자 로그인을 시도하므로,
#   로그인 시험이 끝난 뒤(아래 0번 다음)에 불러옵니다.

# 거래소 로그인 주소들 (pykrx 안에 적힌 것과 같은 값)
LOGIN_PAGE = "https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001.cmd"
LOGIN_JSP = "https://data.krx.co.kr/contents/MDC/COMS/client/view/login.jsp?site=mdc"
LOGIN_URL = "https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001D1.cmd"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


# ------------------------------------------
# 0) 거래소 로그인을 한 번만 시험해 보기
# ------------------------------------------
def 로그인_시험():
    아이디 = os.getenv("KRX_ID")       # 깃허브 비밀 보관함에서 온 아이디
    비밀번호 = os.getenv("KRX_PW")     # 깃허브 비밀 보관함에서 온 비밀번호
    if not (아이디 and 비밀번호):
        print("[로그인] 비밀 보관함에 KRX_ID 또는 KRX_PW가 없습니다.")
        return False

    세션 = requests.Session()           # 거래소와 대화할 창구 하나 열기
    # 로그인 화면을 먼저 열어 두는 준비 단계 (사람이 사이트에 들어가는 것과 같음)
    세션.get(LOGIN_PAGE, headers={"User-Agent": USER_AGENT}, timeout=15)
    세션.get(LOGIN_JSP, headers={"User-Agent": USER_AGENT, "Referer": LOGIN_PAGE}, timeout=15)
    보낼값 = {"mbrNm": "", "telNo": "", "di": "", "certType": "",
            "mbrId": 아이디, "pw": 비밀번호}
    머리말 = {"User-Agent": USER_AGENT, "Referer": LOGIN_PAGE}
    try:
        답 = 세션.post(LOGIN_URL, data=보낼값, headers=머리말, timeout=15).json()
    except Exception as 오류:
        print("[로그인] 거래소가 응답하지 않습니다 (해외 접속 차단 가능성):", 오류)
        return False

    코드 = 답.get("_error_code", "")
    # CD011 = 다른 곳에서 이미 로그인 중 → '그래도 로그인' 표시를 붙여 한 번 더 보냄
    if 코드 == "CD011":
        보낼값["skipDup"] = "Y"
        답 = 세션.post(LOGIN_URL, data=보낼값, headers=머리말, timeout=15).json()
        코드 = 답.get("_error_code", "")

    if 코드 == "CD001":                 # CD001 = 정상 로그인
        print("[로그인] 성공")
        return True
    # 실패 이유를 그대로 보여 줌 (비밀번호는 절대 출력하지 않음)
    print("[로그인] 실패 - 거래소 답변 코드:", 코드)
    print("[로그인] 거래소 메시지:", 답.get("_error_message", "(없음)"))
    return False


로그인됨 = 로그인_시험()
if not 로그인됨:
    # 실패했으면 pykrx가 혼자 여러 번 다시 시도하지 않도록 로그인 정보를 지움
    os.environ.pop("KRX_ID", None)
    os.environ.pop("KRX_PW", None)
    print("[로그인] 이번 실행에서는 더 시도하지 않습니다. 거래대금 없이 진행합니다.")

# 로그인 시험이 끝났으니 이제 pykrx를 불러옴
from pykrx import stock   # 한국 주가를 받아 주는 무료 도구

os.makedirs("data", exist_ok=True)   # data 폴더 만들기

시작일 = "20160101"
종료일 = "20251231"
종목코드 = "005930"   # 삼성전자

# 1) 수정주가 (분할이 반영된 가격) 받기
가격 = stock.get_market_ohlcv(시작일, 종료일, 종목코드)

# 2) 원래 자료 받기 - 여기에만 '거래대금' 칸이 있음
원자료 = stock.get_market_ohlcv(시작일, 종료일, 종목코드, adjusted=False)
print("원자료에 있는 칸 이름:", list(원자료.columns))

# 3) 거래대금을 수정주가 표에 붙이기 (같은 날짜끼리 짝지어 붙음)
if "거래대금" in 원자료.columns:
    가격["거래대금"] = 원자료["거래대금"]
else:
    print("※ 거래대금을 받지 못했습니다. (거래소 로그인이 필요할 수 있음)")

# 4) 거래정지일 빼기 - 거래량이 0인 날은 가격이 0으로 들어오므로 제외
빼기전 = len(가격)
가격 = 가격[가격["거래량"] > 0]
print("거래정지로 뺀 날 수:", 빼기전 - len(가격))

# 5) 액면분할 전후가 잘 이어지는지 화면에 확인
print("2018년 분할 전후 확인:")
print(가격.loc["2018-04-25":"2018-05-10"])
print("전체 줄 수:", len(가격))

# 6) 엑셀에서 한글이 안 깨지게 저장
가격.to_csv("data/005930_daily.csv", encoding="utf-8-sig")
print("저장 완료: data/005930_daily.csv")
