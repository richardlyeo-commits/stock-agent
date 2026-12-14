# 버전: 20261214-02 (새 파일: 상위 30 카드에 붙일 '위험 표시' 만들기)
# 하는 일: top30_screen.json 의 종목마다 한국투자증권(KIS)에 물어봐서
#          ① 거래소 경고(투자주의·경고·위험, 관리종목, 거래정지, 단기과열)
#          ② 지난 결산 적자 (EPS = 주식 1주당 번 돈, 0보다 작으면 적자)
#          ③ 최근 14일 뉴스 제목에 위험 단어(투자경고 예고, 전환사채, 유상증자 등)
#          를 '위험표시' 칸에 적습니다.
# 주의: 표시가 없다고 안전하다는 뜻이 아닙니다. 분기 적자 등은 아직 못 봅니다.
import json                      # 결과 파일을 읽고 쓰는 도구
import os                        # 비밀 보관함의 값을 읽는 도구
import sys                       # 프로그램을 끝낼 때 쓰는 도구
import time                      # 잠깐 쉬는 도구
from datetime import datetime, timedelta
import requests                  # 인터넷에 요청을 보내는 도구
from top30_daily import BASE, KST        # 기존 파일에서 서버 주소와 한국 시간을 빌려 씀

WORDS = ("투자주의", "투자경고", "투자위험", "거래정지", "관리종목", "불성실",
         "전환사채", "신주인수권", "유상증자", "감자", "횡령", "배임")   # 제목에서 찾을 단어
NEWS_DAYS = 14                                                          # 며칠 전 뉴스까지 볼까
WARN_CODE = {"01": "투자주의", "02": "투자경고", "03": "투자위험"}
STATE_CODE = {"51": "관리종목", "58": "거래정지", "59": "단기과열"}


def get_token(key, secret):
    """접속 열쇠를 받습니다. KIS는 1분에 한 번만 내주므로, 거절되면 65초 뒤 다시 시도합니다."""
    for _ in range(3):
        r = requests.post(f"{BASE}/oauth2/tokenP", timeout=30,
                          json={"grant_type": "client_credentials", "appkey": key, "appsecret": secret})
        if r.status_code == 200 and r.json().get("access_token"):
            return r.json()["access_token"]
        print("열쇠를 아직 못 받았습니다. 65초 기다립니다.")
        time.sleep(65)
    sys.exit("실패: 접속 열쇠를 받지 못했습니다.")


def ask(path, tr_id, params, auth):
    """KIS에 한 번 물어봅니다. 실패하면 오류를 냅니다."""
    r = requests.get(BASE + path, headers={**auth, "tr_id": tr_id}, params=params, timeout=30)
    r.raise_for_status()
    body = r.json()
    if body.get("rt_cd") != "0":
        raise RuntimeError(body.get("msg1", "알 수 없는 오류"))
    time.sleep(0.2)
    return body.get("output") or []


def flags_for(code, name, auth):
    """종목 하나의 위험 표시 목록을 만듭니다. 확인에 실패한 항목은 '확인 못 함'으로 남깁니다."""
    flags = []
    try:                                                    # ①② 시세 정보에서 경고와 적자 확인
        q = ask("/uapi/domestic-stock/v1/quotations/inquire-price", "FHKST01010100",
                {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}, auth)
        for table, field in ((WARN_CODE, "mrkt_warn_cls_code"), (STATE_CODE, "iscd_stat_cls_code")):
            v = table.get(q.get(field, ""))
            if v and v not in flags:
                flags.append(v)
        if float(q.get("eps") or 0) < 0:
            flags.append("지난 결산 적자")
    except Exception as e:
        print(f"{name} 시세 확인 실패: {e}")
        flags.append("경고·적자 확인 못 함")
    try:                                                    # ③ 뉴스 제목 확인
        p = {k: "" for k in ("FID_NEWS_OFER_ENTP_CODE", "FID_COND_MRKT_CLS_CODE", "FID_TITL_CNTT",
                             "FID_INPUT_DATE_1", "FID_INPUT_HOUR_1", "FID_RANK_SORT_CLS_CODE", "FID_INPUT_SRNO")}
        p["FID_INPUT_ISCD"] = code
        news = ask("/uapi/domestic-stock/v1/quotations/news-title", "FHKST01011800", p, auth)
        since = (datetime.now(KST) - timedelta(days=NEWS_DAYS)).strftime("%Y%m%d")
        seen = set()
        for n in news:
            title, day = n.get("hts_pbnt_titl_cntt", ""), n.get("data_dt", "")
            word = next((w for w in reversed(WORDS) if w in title), None)
            if day >= since and name in title and word and word not in seen:
                if word == "투자경고" and "예고" in title:
                    flags.append("투자경고 예고")
                else:
                    flags.append(f"뉴스: {word}")
                seen.add(word)
    except Exception as e:
        print(f"{name} 뉴스 확인 실패: {e}")
        flags.append("뉴스 확인 못 함")
    return flags


def main():
    key, secret = os.getenv("KIS_APP_KEY"), os.getenv("KIS_APP_SECRET")
    if not (key and secret):
        sys.exit("실패: KIS 열쇠가 없습니다.")
    with open("top30_screen.json", encoding="utf-8") as f:
        data = json.load(f)
    auth = {"authorization": f"Bearer {get_token(key, secret)}", "appkey": key, "appsecret": secret, "custtype": "P"}
    for r in data["종목"]:
        r["위험표시"] = flags_for(r["코드"], r["이름"], auth)
        print(r["이름"], r["위험표시"] or "표시 없음")
    for path in ("top30_screen.json", os.path.join("data", "top30", f"screen_{data['기록기준일']}.json")):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    print("위험 표시 저장 완료")


if __name__ == "__main__":
    main()
