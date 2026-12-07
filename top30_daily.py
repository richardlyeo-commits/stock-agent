# 버전: 20261207-01
# 하는 일: 평일 장이 끝난 뒤, 한국투자증권(KIS)에서 '오늘 거래대금 상위 종목'을 받아
#          ETF·ETN·우선주를 빼고 '개별 주식 상위 30개'를 날짜별 파일로 쌓습니다.
#          (하루 순위를 매일 기록해 두면, 나중에 "그날의 상위 30"으로 과거 시험을 할 수 있습니다.)
# 저장 위치: data/top30/날짜.json (그날의 기록), data/top30/latest.json (가장 최근 기록)
# 지키는 것: 앱 키·앱 시크릿은 화면(로그)에 절대 찍지 않습니다. (공개 저장소라서 로그도 누구나 봄)
import json                    # 결과를 파일로 저장하는 도구
import os                      # 깃허브 비밀 보관함의 값·폴더를 다루는 도구
import re                      # 글자 패턴(예: 'KODEX'로 시작하나?)을 찾는 도구
import sys                     # 프로그램을 끝낼 때 쓰는 도구
from datetime import datetime, timedelta, timezone   # 한국 시간을 다루는 도구
import requests                # 인터넷에 요청을 보내는 도구

BASE = "https://openapi.koreainvestment.com:9443"   # 한국투자증권 실전 서버 (시세 조회용)
KST = timezone(timedelta(hours=9))                   # 한국 시간
KEEP = 30                                            # 남길 개별 주식 수
OUT_DIR = os.path.join("data", "top30")              # 기록을 저장할 폴더

# ---- ETF·ETN을 가려내는 기준 (이름에 이런 글자가 있거나 이런 글자로 시작하면 제외) ----
ETF_BRANDS = ("KODEX", "TIGER", "SOL", "ACE", "RISE", "KBSTAR", "HANARO", "PLUS", "ARIRANG", "KOSEF",
              "TIMEFOLIO", "WOORI", "마이티", "히어로즈", "TRUSTON", "1Q", "KIWOOM", "FOCUS", "WON ", "BNK")
ETF_WORDS = ("ETN", "레버리지", "인버스", "선물", "ETF")


def is_individual_stock(code, name):
    """개별 주식이면 True, ETF·ETN·우선주면 False.
    - ETN 코드는 Q로 시작합니다.
    - 이름이 ETF 브랜드로 시작하거나 ETF 관련 글자(레버리지·인버스 등)를 포함하면 ETF로 봅니다.
    - 우선주 코드는 끝자리가 0이 아닙니다. (예: 삼성전자우 005935)"""
    if code.startswith("Q"):
        return False
    if name.upper().startswith(ETF_BRANDS) or any(w in name for w in ETF_WORDS):
        return False
    if not code.endswith("0"):          # 보통주는 끝자리가 0, 우선주는 5·7·9 등
        return False
    return True


def get_token(app_key, app_secret):
    """접속 열쇠(토큰)를 받습니다. 실패하면 이유만 보여 주고 끝냅니다. (키 값은 안 보여 줌)"""
    r = requests.post(f"{BASE}/oauth2/tokenP",
                      json={"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret},
                      timeout=30)
    if r.status_code != 200 or not r.json().get("access_token"):
        print("실패: 토큰을 받지 못했습니다.", r.status_code, r.text[:200])
        sys.exit(1)
    return r.json()["access_token"]


def get_ranking(token, app_key, app_secret, market_code):
    """거래대금 순위 30개를 받습니다. market_code: 0001 = 코스피, 1001 = 코스닥"""
    headers = {"content-type": "application/json; charset=utf-8", "authorization": f"Bearer {token}",
               "appkey": app_key, "appsecret": app_secret, "tr_id": "FHPST01710000", "custtype": "P"}
    params = {"FID_COND_MRKT_DIV_CODE": "J", "FID_COND_SCR_DIV_CODE": "20171",
              "FID_INPUT_ISCD": market_code, "FID_DIV_CLS_CODE": "0",
              "FID_BLNG_CLS_CODE": "3",            # 3 = 거래금액(거래대금) 순
              "FID_TRGT_CLS_CODE": "111111111", "FID_TRGT_EXLS_CLS_CODE": "0000000000",
              "FID_INPUT_PRICE_1": "", "FID_INPUT_PRICE_2": "", "FID_VOL_CNT": "", "FID_INPUT_DATE_1": ""}
    r = requests.get(f"{BASE}/uapi/domestic-stock/v1/quotations/volume-rank",
                     headers=headers, params=params, timeout=30)
    if r.status_code != 200:
        print("실패: 순위를 받지 못했습니다.", market_code, r.status_code, r.text[:200])
        sys.exit(1)
    return r.json().get("output") or []


def main():
    app_key, app_secret = os.getenv("KIS_APP_KEY"), os.getenv("KIS_APP_SECRET")
    if not (app_key and app_secret):
        print("실패: 비밀 보관함에 KIS_APP_KEY 또는 KIS_APP_SECRET 이 없습니다.")
        sys.exit(1)
    token = get_token(app_key, app_secret)

    rows, excluded = [], []
    for market_code, market in (("0001", "KOSPI"), ("1001", "KOSDAQ")):   # 코스피·코스닥을 따로 받아 합침
        for x in get_ranking(token, app_key, app_secret, market_code):
            code, name = x.get("mksc_shrn_iscd", ""), x.get("hts_kor_isnm", "")
            if not code:
                continue
            if is_individual_stock(code, name):
                rows.append({"code": code, "name": name, "market": market,
                             "price": int(x.get("stck_prpr") or 0),
                             "change_rate": float(x.get("prdy_ctrt") or 0),
                             "volume": int(x.get("acml_vol") or 0),
                             "trading_value_eok": round(int(x.get("acml_tr_pbmn") or 0) / 1e8)})   # 원 → 억원
            else:
                excluded.append(name)

    rows.sort(key=lambda d: d["trading_value_eok"], reverse=True)     # 거래대금 큰 순서
    rows = rows[:KEEP]
    for i, d in enumerate(rows, 1):
        d["rank"] = i
    print(f"개별 주식 {len(rows)}개 선택, 제외 {len(excluded)}개 (ETF·ETN·우선주)")
    print("제외된 이름(확인용):", ", ".join(excluded[:40]))
    for d in rows:
        print(f"  {d['rank']:>2}위 {d['name']} ({d['code']}, {d['market']}) {d['change_rate']:+.2f}% 거래대금 {d['trading_value_eok']:,}억")
    if len(rows) < 10:       # 너무 적게 나오면 뭔가 이상한 것이니 저장하지 않고 멈춤
        print("실패: 개별 주식이 너무 적게 나왔습니다. 저장하지 않습니다.")
        sys.exit(1)

    today = datetime.now(KST).strftime("%Y-%m-%d")
    os.makedirs(OUT_DIR, exist_ok=True)
    latest_path = os.path.join(OUT_DIR, "latest.json")
    # 쉬는 날(공휴일)에는 순위가 전 영업일 그대로라서, 어제와 똑같으면 저장하지 않습니다.
    if os.path.exists(latest_path):
        old = json.load(open(latest_path, encoding="utf-8"))
        if [d["code"] for d in old["items"]] == [d["code"] for d in rows] and \
           [d["trading_value_eok"] for d in old["items"]] == [d["trading_value_eok"] for d in rows]:
            print("전 영업일과 똑같아서(쉬는 날) 저장하지 않습니다.")
            return
    record = {"date": today, "saved_at": datetime.now(KST).isoformat(timespec="seconds"),
              "basis": "거래대금 순 개별 주식 상위 30 (ETF·ETN·우선주 제외, 장 마감 후 기록)", "items": rows}
    for path in (os.path.join(OUT_DIR, f"{today}.json"), latest_path):
        json.dump(record, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("저장 완료:", today)


if __name__ == "__main__":
    main()
