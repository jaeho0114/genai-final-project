"""🏦 실제 은행 적금 상품 받아오기 — 금융감독원 '금융상품 한눈에' 오픈API → tools/products.json

사용: python -m tools.fetch_products      (또는 상품갱신.bat 더블클릭)
필요: .env 파일에 FINLIFE_API_KEY=인증키   (https://finlife.fss.or.kr 오픈API 에서 무료 발급)

흐름
  ① API 호출   savingProductsSearch (권역 020000 = 은행) → 상품 기본정보(baseList) + 기간별 금리(optionList)
  ② 정리       은행 이름 다듬기, 기간별 [기본금리, 최고금리] 표 만들기
  ③ 문장 해석  가입대상·한도는 문장으로만 와서 정규식으로 나이·월 한도를 뽑는다. 못 뽑으면 None(= 은행 확인)
  ④ 저장       products.json 으로 저장해 Git 에 함께 올린다 → 시연 날 인터넷·키가 없어도 같은 데이터로 동작
"""
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).parent / "products.json"
URL = "http://finlife.fss.or.kr/finlifeapi/savingProductsSearch.json?auth={key}&topFinGrpNo=020000&pageNo={page}"


def read_key():
    env = ROOT / ".env"
    for line in (env.read_text(encoding="utf-8").splitlines() if env.exists() else []):
        if line.startswith("FINLIFE_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("FINLIFE_API_KEY 가 없습니다. .env 파일에 FINLIFE_API_KEY=인증키 를 적어 주세요.")


# ── ① API 호출 ────────────────────────────────────────────────────
def fetch(key):
    base, options, page, last = [], [], 1, 1
    while page <= last:
        with urllib.request.urlopen(URL.format(key=key, page=page), timeout=20) as r:
            res = json.load(r)["result"]
        if res["err_cd"] != "000":
            sys.exit(f"API 오류 {res['err_cd']}: {res['err_msg']}")
        base += res["baseList"]
        options += res["optionList"]
        last = int(res["max_page_no"])
        page += 1
    return base, options


# ── ③ 문장에서 숫자 뽑기 ──────────────────────────────────────────
def won(text):
    """'5백만' '1,000만' '1천' '50만' → 원 단위 정수"""
    m = re.fullmatch(r"([\d,]+)([천백]?)(만?)", text)
    n = int(m.group(1).replace(",", ""))
    n *= {"천": 1000, "백": 100, "": 1}[m.group(2)]
    return n * (10000 if m.group(3) else 1)


AMOUNT = r"([\d,]+[천백]?만?)원"


def monthly_limits(note):
    """비고 문장에서 (월최소, 월최대). 매일·매주·분기 단위 상품은 월 한도로 볼 수 없어 None."""
    if re.search(r"분기|1일|매일|1회", note):
        return None, None
    lo = re.search(AMOUNT + r"\s*이상", note) or re.search(r"(?:최저|최소)\S*\s*:?\s*" + AMOUNT, note)
    hi = re.search(AMOUNT + r"\s*(?:이하|이내|까지)", note) or re.search(r"(?:(?<!최저)한도|최대[^:\d]{0,8})\s*:?\s*월?\s*" + AMOUNT, note)
    return (won(lo.group(1)) if lo else None), (won(hi.group(1)) if hi else None)


def age_range(member):
    """가입대상 문장에서 (최소 나이, 최대 나이). 예: '만19세~만34세' → (19, 34), '만 17세 미만' → (None, 16)"""
    m = re.search(r"(\d+)세\s*~\s*만?\s*(\d+)세", member)
    if m:
        return int(m.group(1)), int(m.group(2))
    lo = hi = None
    for n, word in re.findall(r"(\d+)세\s*(이상|미만|이하)", member):
        if word == "이상":
            lo = int(n)
        else:
            hi = int(n) - (word == "미만")
    return lo, hi


def special_saving(name, note):
    """매일·매주 넣는 특수 방식(26주적금, 한달적금 등) — 월 납입액으로 비교할 수 없다"""
    return bool(re.search(r"26주|31일|한달|미니", name) or re.search(r"1일|매일", note))


def clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("·", "")).strip()


# ── ② 정리 ────────────────────────────────────────────────────────
def build(base, options):
    rates = {}                                                  # (상품코드, 적립방식, 이자방식) → {기간: [기본, 최고]}
    for o in options:
        k = (o["fin_prdt_cd"], o["rsrv_type_nm"], o["intr_rate_type_nm"])
        rates.setdefault(k, {})[o["save_trm"]] = [o["intr_rate"], o["intr_rate2"]]

    products = []
    for b in base:
        member, note = clean(b["join_member"]), clean(b["etc_note"])
        if "법인" in member and not re.search(r"개인(?!사업자)", member):
            continue                                            # 법인·기업 전용 상품은 뺀다
        bank = re.sub(r"주식회사", "", b["kor_co_nm"]).strip()
        lo, hi = monthly_limits(note)
        age_lo, age_hi = age_range(member)
        for (code, rsrv, itype), terms in rates.items():
            if code != b["fin_prdt_cd"]:
                continue
            products.append({
                "은행": bank,
                "상품명": clean(b["fin_prdt_nm"]),
                "종류": "자유적금" if rsrv == "자유적립식" else "정기적금",
                "이자": itype,                                   # 단리 / 복리
                "금리": {t: r for t, r in sorted(terms.items(), key=lambda x: int(x[0]))},
                "월최소": lo, "월최대": hi,
                "나이최소": age_lo, "나이최대": age_hi,
                "특수납입": special_saving(b["fin_prdt_nm"], note),
                "가입대상": member,
                "우대조건": clean(b["spcl_cnd"]),
                "가입방법": clean(b["join_way"]),
                "비고": note,
            })
    return products


def main():
    base, options = fetch(read_key())
    products = build(base, options)
    month = base[0]["dcls_month"]
    data = {"출처": "금융감독원 금융상품 한눈에(finlife.fss.or.kr) 오픈API — 은행 적금",
            "공시월": f"{month[:4]}년 {int(month[4:])}월",
            "조회일": date.today().isoformat(),
            "상품": products}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"저장: {OUT.name} — 은행 적금 {len(products)}개 ({data['공시월']} 공시, {data['조회일']} 조회)")


if __name__ == "__main__":
    main()
