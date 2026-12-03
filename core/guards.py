"""안전장치(가드) — 프롬프트로 '부탁'하지 않고 코드로 직접 막는다.

    mask_pii           개인정보(주민번호·카드·전화·계좌)를 모델에 닿기 전에 가린다
    check_user_values  사용자가 말하지 않은 금액으로 도구를 실행하지 못하게 한다
    unknown_money      답에 나온 금액 중 근거(사용자 말·도구 결과)에 없는 것을 찾는다
"""
import re

from core import config

# ── 1. 개인정보 가림 ──────────────────────────────────────────────
PII_PATTERNS = [
    (re.compile(r"\d{6}\s*-\s*[1-4]\d{6}"), "[주민번호 가림]"),
    (re.compile(r"\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}"), "[카드번호 가림]"),
    (re.compile(r"01[016789][\s-]?\d{3,4}[\s-]?\d{4}"), "[전화번호 가림]"),
    (re.compile(r"\d{2,6}-\d{2,6}-\d{2,8}"), "[계좌번호 가림]"),
]


def mask_pii(text):
    """입력에서 개인정보 패턴을 찾아 가린다. → (가린 글, 가린 개수)"""
    count = 0
    for pattern, repl in PII_PATTERNS:
        text, n = pattern.subn(repl, text)
        count += n
    return text, count


# ── 2. 금액 읽기 도우미 ───────────────────────────────────────────
UNIT = {"만": 10000, "천": 1000}
AMOUNT_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(만|천)?")        # 숫자 (원 없어도)
MONEY_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(만|천)?\s*원")     # '원'이 붙은 금액


def amounts_in(text):
    """'10만원', '10,320원', '5천' 같은 표현을 숫자 집합으로. {100000, 10320, 5000, ...}"""
    return {int(float(n.replace(",", "")) * UNIT.get(u, 1)) for n, u in AMOUNT_RE.findall(text or "")}


def money_in(text):
    """'1,224,745원', '20만원' 처럼 '원'이 붙은 금액만 숫자 리스트로."""
    return [int(float(n.replace(",", "")) * UNIT.get(u, 1)) for n, u in MONEY_RE.findall(text or "")]


# ── 3. 값 지어내기 방지 (도구 실행 전) ─────────────────────────────
# 실제 테스트에서 발견: "한 달 알바비 얼마야?"(시급 없음)에 모델이 docstring 예시값(10320원, 20시간)을 넣어 계산했다.
MUST_BE_SAID = {"calc_alba_pay": ["hourly_wage"],          # 도구 이름 → 사용자가 반드시 말했어야 하는 금액 인자
                "calc_savings": ["monthly_amount"],
                "plan_budget": ["monthly_income"]}


def check_user_values(name, args, user_text, tool_text=""):
    """금액 인자가 사용자 말(또는 앞선 도구 결과)에 있는 숫자인지 확인. 문제가 있으면 모델에게 돌려줄 문장."""
    args = args or {}
    said = amounts_in(user_text) | amounts_in(tool_text)
    # 실제 테스트에서 발견: "시급 11000원에 주 18시간" 에 모델이 말하지도 않은 3.3% 공제(tax_33=true)를 넣었다
    if name == "calc_alba_pay" and args.get("tax_33") and not re.search(r"3\.3|떼|공제|프리랜서|사업소득", user_text):
        return ("[실행 안 함] 사용자가 3.3% 공제를 말하지 않았습니다. tax_33 를 빼고(false) 다시 호출하세요. "
                "공제 여부가 궁금하면 답에서 따로 안내하세요.")
    for key in MUST_BE_SAID.get(name, []):
        v = args.get(key)
        if v is None:
            continue
        if key == "hourly_wage" and "최저" in user_text and int(v) == config.MIN_WAGE:
            continue                                          # "최저시급으로" 라고 말한 경우
        if int(v) not in said:
            return f"[실행 안 함] {key}={v} 는 사용자가 말한 값이 아닙니다. 값을 지어내지 말고 사용자에게 직접 물어보세요."
    return None


# ── 4. 근거 없는 금액 찾기 (답변 후) ───────────────────────────────
def unknown_money(answer, known_text):
    """답변의 금액 중 근거(사용자 말·도구 결과)에 없는 것. 반올림('약 122만원')을 감안해 0.5% 차이까지는 같은 값으로 본다.
    (1% 였을 때: 모델이 암산한 208,143원이 상관없는 기본급 206,400원과 '비슷하다'며 통과된 적이 있다)"""
    known = set(money_in(known_text)) | amounts_in(known_text) | {config.MIN_WAGE}
    return [v for v in money_in(answer)
            if v >= 1000 and not any(abs(v - k) <= max(k * 0.005, 1) for k in known)]
