# ==========================================
# 거래소(KRX) 로그인 시험 도구
# 버전: 20261205-01
# 하는 일: 거래소 로그인을 '딱 한 번만' 시험하고, 실패하면 이유를 보여 줌.
#          실패하면 로그인 정보를 지워서 pykrx가 혼자 여러 번 다시 시도하지 않게 함
#          (비밀번호를 여러 번 틀려 계정이 잠기는 것을 막기 위함)
# 쓰는 법: 다른 파일 맨 위에서 pykrx보다 '먼저'
#          import krx_login; krx_login.확인()  을 부른다.
#          (pykrx는 불러오는 순간 혼자 로그인을 시도하기 때문)
# ==========================================

import os          # 컴퓨터에 저장된 설정값(아이디 등)을 읽는 도구
import requests    # 인터넷 사이트에 요청을 보내는 도구

# 거래소 로그인 주소들 (pykrx 안에 적힌 것과 같은 값)
LOGIN_PAGE = "https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001.cmd"
LOGIN_JSP = "https://data.krx.co.kr/contents/MDC/COMS/client/view/login.jsp?site=mdc"
LOGIN_URL = "https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001D1.cmd"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def 확인():
    """로그인을 한 번 시험한다. 성공하면 True, 실패하면 False."""
    아이디 = os.getenv("KRX_ID")       # 깃허브 비밀 보관함에서 온 아이디
    비밀번호 = os.getenv("KRX_PW")     # 깃허브 비밀 보관함에서 온 비밀번호
    if not (아이디 and 비밀번호):
        print("[로그인] 비밀 보관함에 KRX_ID 또는 KRX_PW가 없습니다.")
        return False

    세션 = requests.Session()           # 거래소와 대화할 창구 하나 열기
    머리말 = {"User-Agent": USER_AGENT, "Referer": LOGIN_PAGE}
    보낼값 = {"mbrNm": "", "telNo": "", "di": "", "certType": "",
            "mbrId": 아이디, "pw": 비밀번호}
    try:
        # 사람이 로그인 화면에 들어가는 것과 같은 준비 단계
        세션.get(LOGIN_PAGE, headers={"User-Agent": USER_AGENT}, timeout=15)
        세션.get(LOGIN_JSP, headers=머리말, timeout=15)
        답 = 세션.post(LOGIN_URL, data=보낼값, headers=머리말, timeout=15).json()
        코드 = 답.get("_error_code", "")
        # CD011 = 다른 곳에서 이미 로그인 중 → '그래도 로그인' 표시를 붙여 한 번 더
        if 코드 == "CD011":
            보낼값["skipDup"] = "Y"
            답 = 세션.post(LOGIN_URL, data=보낼값, headers=머리말, timeout=15).json()
            코드 = 답.get("_error_code", "")
    except Exception as 오류:
        print("[로그인] 거래소가 응답하지 않습니다:", 오류)
        코드, 답 = "응답없음", {}

    if 코드 == "CD001":                 # CD001 = 정상 로그인
        print("[로그인] 성공")
        return True

    # 실패 이유를 그대로 보여 줌 (비밀번호는 절대 출력하지 않음)
    print("[로그인] 실패 - 거래소 답변 코드:", 코드)
    print("[로그인] 거래소 메시지:", 답.get("_error_message", "(없음)"))
    os.environ.pop("KRX_ID", None)      # pykrx가 다시 시도하지 못하게 지움
    os.environ.pop("KRX_PW", None)
    return False
