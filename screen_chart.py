# 버전: 20261226-02
# 하는 일: 네 화면(관심종목·TOP30·미국·E안)의 종목을 한곳에 모아 '차트 상태'를 계산해 chart.json 으로 저장합니다. (화면: chart.html)
# 주의: 설명만 보여 주는 도구입니다. 사라/팔아라는 뜻이 아니며, 후보를 고르는 데에도 쓰지 않습니다.
import json, time
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import screen_E as E          # E안에서 만든 계산(월봉 묶기, 봉 모양, 차트 설명)을 그대로 빌려 씀

한국시간 = timezone(timedelta(hours=9))


def 읽기(파일):
    """저장된 결과 파일을 읽습니다. 없거나 깨졌으면 빈 값을 돌려줍니다."""
    try:
        with open(파일, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("읽기 실패:", 파일, e)
        return {}


def 모으기(관심, top30, 미국, e안):
    """네 결과에서 종목을 모읍니다. 같은 종목이 여러 화면에 있으면 한 번만 담고 이름표를 여러 개 붙입니다."""
    모음 = {}

    def 담기(코드, 이름, 구분):
        if not 코드:
            return
        칸 = 모음.setdefault(str(코드), {"코드": str(코드), "이름": 이름 or str(코드), "구분": []})
        if 구분 not in 칸["구분"]:
            칸["구분"].append(구분)

    for r in 관심.get("종목", []):
        담기(r.get("코드"), r.get("이름"), "관심")
    for r in top30.get("종목", []):
        담기(r.get("코드"), r.get("이름"), "TOP30")
    for r in 미국.get("종목", []):                      # 미국은 500개라서 살 신호·거래대금 폭발 종목만
        if r.get("살신호") or r.get("거래대금폭발"):
            담기(r.get("티커"), r.get("이름"), "미국")
    후보 = e안.get("후보", {})
    for r in 후보.get("지난달", []) + 후보.get("이번달", []):
        담기(r.get("코드"), r.get("이름"), "E안 후보")
    for r in e안.get("대기", []):
        담기(r.get("코드"), r.get("이름"), "E안 대기")
    return list(모음.values())


def 계산(df):
    """한 종목의 하루 시세로 화면에 보여 줄 값을 만듭니다."""
    m = E.월봉(df)
    선 = m["종가"].rolling(10).mean()                    # 월봉 10선
    평소 = m["대금"].shift(1).rolling(12).mean()          # 이번 달을 뺀 직전 12개월 평균
    def 값(x, 자리):                                      # 자료가 모자라면 None (화면에 '확인 못 함')
        return None if x != x else round(float(x), 자리)
    return {"기준일": str(df.index[-1].date()), "종가": float(df["Close"].iloc[-1]),
            "선대비": 값((m["종가"].iloc[-1] / 선.iloc[-1] - 1) * 100, 1),
            "대금배수": 값(m["대금"].iloc[-1] / 평소.iloc[-1], 2),
            "차트": E.차트설명(df)}


def main():
    import FinanceDataReader as fdr                      # 시세를 받는 도구
    시작 = (datetime.now(한국시간) - timedelta(days=1100)).strftime("%Y-%m-%d")
    대상 = 모으기(읽기("results.json"), 읽기("top30_screen.json"), 읽기("us_screen.json"), 읽기("e_screen.json"))

    def 받기(칸):
        for _ in range(3):                               # 일시 오류는 3번까지 다시 시도
            try:
                df = fdr.DataReader(칸["코드"], 시작)
                df = df[(df["Close"] > 0) & (df["Volume"] > 0)]
                return {**칸, **계산(df)}
            except Exception as e:
                오류 = str(e)
                time.sleep(1)
        print("실패:", 칸["코드"], 오류)
        return {**칸, "오류": "시세를 확인 못 함"}

    with ThreadPoolExecutor(8) as ex:
        목록 = list(ex.map(받기, 대상))
    실패 = sum("오류" in r for r in 목록)
    if not 목록 or 실패 > len(목록) * 0.2:                 # 너무 많이 실패하면 이전 결과를 덮어쓰지 않음
        raise SystemExit(f"시세 받기 실패 {실패}/{len(목록)} - 저장하지 않습니다.")
    out = {"버전": "20261226-02", "기준시각": datetime.now(한국시간).isoformat(timespec="minutes"), "종목": 목록}
    with open("chart.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("저장 완료 /", len(목록), "종목 / 실패", 실패)


if __name__ == "__main__":
    main()
