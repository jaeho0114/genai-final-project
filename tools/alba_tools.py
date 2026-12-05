"""🔧 에이전트 도구 5개 — 3장 2부 실습과 같은 구조 (@tool + docstring + 본문 + 반환 문장).

모델이 보는 건 이름·docstring·인자뿐이다. 그래서 docstring 에 입력 형식, 예시 값, 생략 시 동작을 적고
오류는 예외 대신 "다음에 할 일" 문장으로 돌려준다.

  search_guide              RAG: 안내 문서 검색 (주휴수당, 세금, 적금 기초, 적금 상품 고르는 법, 사기 주의)
  calc_alba_pay             계산: 주급·월급 (기본급 + 주휴수당 - 3.3% 공제), 최저임금 미달 경고
  calc_savings              계산: 적금 만기 금액 (단리, 이자소득세 15.4%)
  compare_savings_products  조회+계산: 조건에 맞는 실제 은행 적금(금융감독원 공시)을 골라 만기 금액 비교
  plan_budget               계산: 50/30/20 예산 나누기
"""
import json
import re
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

from core import config
from rag import Retriever

PRODUCTS = json.loads((Path(__file__).parent / "products.json").read_text(encoding="utf-8"))   # fetch_products.py 로 받은 실제 상품
retriever = None                                   # 첫 검색 때 한 번만 만든다 (임베딩 계산이 느리므로)


def _won(x):
    return f"{int(x):,}원"


# ── 도구 1 · RAG 검색 ─────────────────────────────────────────────
@tool(parse_docstring=True)
def search_guide(query: str) -> str:
    """알바·금융 안내 문서를 검색합니다. 주휴수당 조건, 최저임금, 3.3% 세금, 가산수당, 근로계약서, 퇴직금,
    예금·적금 차이, 우대금리, 중도해지, 예금자보호, 적금 상품 고르는 법, 금융사기 주의 같은 '규칙·설명' 질문에 씁니다.

    Args:
        query: 검색할 질문이나 키워드 (예: 주휴수당 조건, 적금 중도해지)
    """
    global retriever
    if retriever is None:
        retriever = Retriever()
    hits = retriever.search(query)
    if not hits:
        return "관련 문서를 찾지 못했습니다. 문서에 없는 내용이므로 추측하지 말고 '확인할 수 없다'고 안내하세요."
    return "\n\n".join(f"[근거 {i}: {c['source']} > {c['title']}]\n{c['text']}"
                       for i, (_, c) in enumerate(hits, 1))


# ── 도구 2 · 알바비 계산 ──────────────────────────────────────────
@tool(parse_docstring=True)
def calc_alba_pay(hourly_wage: int, hours_per_week: float, weeks: Optional[float] = None,
                  tax_33: bool = False, full_attendance: bool = True) -> str:
    """알바비(주급·월급)를 계산합니다. 기본급 + 주휴수당을 더하고, 3.3% 공제 여부를 반영합니다.
    시급이 최저임금보다 낮으면 경고합니다. 야간·연장 가산수당은 계산하지 않습니다.

    Args:
        hourly_wage: 시급(원). 예: 10320
        hours_per_week: 1주 근무시간(시간). 예: 하루 4시간씩 주 5일이면 20
        weeks: 계산할 주 수. 한 달 월급을 물으면 넣지 마세요(생략하면 자동으로 한 달 평균 4.345주로 계산)
        tax_33: 3.3% 를 떼고 받으면 true, 아니면 false(기본)
        full_attendance: 그 주 근무일을 결근 없이 모두 나갔으면 true(기본). false 면 주휴수당 없음
    """
    if hourly_wage <= 0 or hours_per_week <= 0:
        return "시급과 주 근무시간은 0보다 커야 합니다. 사용자에게 시급과 주 몇 시간 일하는지 다시 물어보세요."
    if hours_per_week > 52:
        return "주 근무시간이 52시간을 넘습니다. 입력이 맞는지 사용자에게 확인하세요."

    base = hourly_wage * hours_per_week                                    # 주 기본급
    if hours_per_week >= 15 and full_attendance:                           # 주휴수당 조건 2가지
        juhyu = min(hours_per_week, 40) / 40 * 8 * hourly_wage
        juhyu_note = f"주휴수당 {_won(juhyu)} (주 {hours_per_week:g}시간 ≥ 15시간, 개근)"
    else:
        juhyu = 0
        juhyu_note = ("주휴수당 0원 (주 15시간 미만)" if hours_per_week < 15
                      else "주휴수당 0원 (결근이 있어 조건 미충족)")
    weekly = base + juhyu

    if weeks and abs(weeks - config.WEEKS_PER_MONTH) < 0.01:              # 모델이 4.345 를 직접 넣어도 '한 달'로 같게 처리
        weeks = None
    n_weeks = weeks if weeks else config.WEEKS_PER_MONTH
    label = f"{weeks:g}주" if weeks else "한 달(평균 4.345주)"
    gross = weekly * n_weeks
    tax = gross * config.TAX_33 if tax_33 else 0

    lines = [f"[1주] 기본급 {_won(base)} (시급 {_won(hourly_wage)} × {hours_per_week:g}시간) + {juhyu_note} = {_won(weekly)}",
             f"[{label}] 세전 {_won(gross)}"]
    if tax_33:
        lines.append(f"[{label}] 3.3% 공제 -{_won(tax)} → 실수령 약 {_won(gross - tax)}")
    else:
        lines.append(f"[{label}] 공제 없이 약 {_won(gross)} (4대보험 가입자는 급여명세서의 공제액을 확인)")
    if hourly_wage < config.MIN_WAGE:
        lines.append(f"⚠ 시급 {_won(hourly_wage)}은 {config.MIN_WAGE_YEAR}년 최저시급 {_won(config.MIN_WAGE)}보다 "
                     f"{_won(config.MIN_WAGE - hourly_wage)} 낮습니다. 고용노동부 1350 상담을 안내하세요.")
    return "\n".join(lines)


# ── 도구 3 · 적금 만기 계산 ───────────────────────────────────────
def _savings(monthly, months, rate, tax_free=False, compound=False):
    """매달 같은 금액을 넣는 적금. (원금, 세전이자, 세후 만기액) 반환.
    단리: 이자 = 월납입 × (연금리/12) × n(n+1)/2
    월복리: k번째 달에 넣은 돈은 k개월 동안 (1+월금리)^k 로 불어난다"""
    principal = monthly * months
    r = rate / 100 / 12
    if compound:
        interest = sum(monthly * ((1 + r) ** k - 1) for k in range(1, months + 1))
    else:
        interest = monthly * r * months * (months + 1) / 2
    after_tax = interest if tax_free else interest * (1 - config.INTEREST_TAX)
    return principal, interest, principal + after_tax


@tool(parse_docstring=True)
def calc_savings(monthly_amount: int, months: int, annual_rate: float, tax_free: bool = False) -> str:
    """정기적금 만기 금액을 계산합니다(단리, 매달 같은 날 납입 가정). 이자소득세 15.4% 를 뺀 실수령액도 보여 줍니다.

    Args:
        monthly_amount: 월 납입액(원). 예: 100000
        months: 가입 기간(개월). 예: 12
        annual_rate: 연 금리(%). 예: 4.5
        tax_free: 비과세 상품이면 true, 일반과세면 false(기본)
    """
    if monthly_amount <= 0 or months <= 0:
        return "월 납입액과 기간은 0보다 커야 합니다. 사용자에게 다시 물어보세요."
    if not 0 < annual_rate < 20:
        return "연 금리는 0~20% 사이 숫자(예: 4.5)로 넣어 주세요."
    principal, interest, total = _savings(monthly_amount, months, annual_rate, tax_free)
    tax_note = "비과세" if tax_free else f"이자소득세 15.4% -{_won(interest * config.INTEREST_TAX)}"
    return (f"월 {_won(monthly_amount)} × {months}개월, 연 {annual_rate}% 단리\n"
            f"원금 {_won(principal)} + 세전 이자 {_won(interest)} ({tax_note})\n"
            f"만기 실수령 약 {_won(total)}")


# ── 도구 4 · 실제 은행 적금 비교 ──────────────────────────────────
def _short(text, n=90):
    return text if len(text) <= n else text[:n] + "…"


# 알바하는 대학생이 '적금만 넣어서는' 채우기 어려운 우대조건 (쉬운 것: 적금 자동이체, 마케팅 동의, 매달 납입, 목표 달성)
HARD_CONDITIONS = {
    "급여·소득 이체": r"급여|소득이체|연금",
    "카드 실적": r"카드",
    "공과금·관리비 자동이체": r"공과금|관리비|통신비|지로",
    "그 은행 첫 거래 고객만": r"신규고객|첫거래|첫 거래|최초거래|미보유|퍼스트 고객",
    "다른 상품 함께 가입": r"동시 ?가입|동일자가입|동시 보유|청약|펀드|정기예금",
    "큰 잔액·VIP": r"평잔|평균잔액|VIP|500만원이상",
    "특정 자격·활동": r"근로자|졸업자|기부|관광지|에너지|단체가입|나라사랑",
    "쿠폰·코드·이벤트": r"쿠폰|코드|랜덤|추천인|이벤트",
    "주거래 실적": r"주거래",
}


EASY_CONDITIONS = r"자동이체|마케팅|매월|목표|만기 ?해지|오픈뱅킹|비대면|퀴즈|서약|통장미발급|입금"


def hard_conditions(p, base, top):
    """우대조건 문장에서 까다로운 조건 이름 목록. 우대폭이 1%p 미만이면 못 채워도 차이가 작으니 빈 목록.
    '우대이율 최대 2%' 처럼 조건을 안 밝힌 상품은 쉬운지 알 수 없으므로 따로 표시한다."""
    if top - base < 1.0:
        return []
    tags = [name for name, pattern in HARD_CONDITIONS.items() if re.search(pattern, p["우대조건"])]
    if not tags and not re.search(EASY_CONDITIONS, p["우대조건"]):
        tags = ["세부 조건이 공시에 없음(은행 확인)"]
    return tags


def _exclude_reason(p, monthly, months, age):
    """가입할 수 없는 이유 (없으면 None). 한도·나이를 문장에서 못 읽은 상품은 제외하지 않고 '은행 확인'으로 둔다."""
    rate = p["금리"].get(str(months))
    if p["특수납입"]:
        return "매일·매주 넣는 방식"
    if not rate or rate[0] is None:
        return "기간 없음"
    if p["월최소"] and monthly < p["월최소"] or p["월최대"] and monthly > p["월최대"]:
        return "월 한도 밖"
    if age is not None and (p["나이최소"] is not None and age < p["나이최소"]
                            or p["나이최대"] is not None and age > p["나이최대"]):
        return "나이 조건"
    return None


@tool(parse_docstring=True)
def compare_savings_products(monthly_amount: int, months: int, age: Optional[int] = None) -> str:
    """월 납입액·기간(·나이)에 가입 가능한 실제 은행 적금 상품(금융감독원 공시 자료)을 찾아,
    최고금리 기준 만기 금액이 큰 순서로 5개를 비교합니다. 특정 상품을 권유하지 않고 조건만 비교합니다.

    Args:
        monthly_amount: 월 납입 가능 금액(원). 예: 100000
        months: 원하는 가입 기간(개월). 예: 6, 12, 24, 36
        age: 만 나이. 생략하면 나이 조건은 따지지 않음
    """
    rows, skipped = [], {}
    for p in PRODUCTS["상품"]:
        reason = _exclude_reason(p, monthly_amount, months, age)
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
            continue
        base, top = p["금리"][str(months)]
        top = top or base
        compound = p["이자"] == "복리"
        _, _, base_total = _savings(monthly_amount, months, base, compound=compound)
        _, _, max_total = _savings(monthly_amount, months, top, compound=compound)
        rows.append((max_total, base_total, p, base, top))

    head = (f"조건: 월 {_won(monthly_amount)}, {months}개월" + (f", 만 {age}세" if age else "") +
            f"\n출처: {PRODUCTS['출처']} · {PRODUCTS['공시월']} 공시 ({PRODUCTS['조회일']} 조회). "
            "만기 금액은 이자소득세 15.4% 를 뗀 금액. 최고금리는 우대조건을 모두 채웠을 때의 금리.")
    out_note = "제외 " + ", ".join(f"{k} {v}개" for k, v in skipped.items()) if skipped else ""
    if not rows:
        return head + "\n가입 가능한 상품이 없습니다. 기간이나 월 납입액을 바꿔 보라고 안내하세요.\n" + out_note
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    lines = [head, f"[가입 가능 {len(rows)}개 중 최고금리 만기 금액 상위 5개]"]
    hard = []
    for i, (max_total, base_total, p, base, top) in enumerate(rows[:5], 1):
        limit = f"월 {_won(p['월최대'])}까지" if p["월최대"] else "월 한도 은행 확인"
        tags = hard_conditions(p, base, top)
        if tags:
            hard.append(f"- {i}번 {p['은행']} {p['상품명']}: {'·'.join(tags)} → 우대를 못 받으면 기본 {base}%, "
                        f"만기 약 {_won(base_total)}")
        lines.append(f"{i}. {p['은행']} {p['상품명']} ({p['종류']}, {p['이자']}) | "
                     f"기본 {base}% → 만기 약 {_won(base_total)} | 최고 {top}% → 만기 약 {_won(max_total)} | "
                     f"{limit} | 가입대상: {_short(p['가입대상'], 40)} | 우대: {_short(p['우대조건'])}"
                     + (" | ⚠ 우대조건 까다로움" if tags else ""))
    if hard:
        lines.append("[⚠ 우대조건이 까다로운 상품 — 따로 알려 줄 것]")
        lines += hard
        easy = [r for r in rows if not hard_conditions(r[2], r[3], r[4])][:3]
        if easy:
            lines.append("[✅ 우대를 못 받아도 손해가 작은 상품 상위 3개 (조건이 쉽거나, 우대폭이 1%p 미만)]")
            lines += [f"- {p['은행']} {p['상품명']} | 기본 {base}% → 만기 약 {_won(bt)} | 최고 {top}% → 만기 약 {_won(mt)}"
                      f" | 우대폭 {round(top - base, 2)}%p"
                      f" | 우대: {_short(p['우대조건'], 60)}" for mt, bt, p, base, top in easy]
    if out_note:
        lines.append(out_note)
    lines.append("가입 전 은행 앱·홈페이지에서 최신 금리와 우대조건을 꼭 확인하라고 안내하세요.")
    return "\n".join(lines)


# ── 도구 5 · 예산 짜기 ────────────────────────────────────────────
@tool(parse_docstring=True)
def plan_budget(monthly_income: int, fixed_costs: Optional[int] = None) -> str:
    """한 달 수입(실수령 알바비)을 50/30/20 방법으로 나눠 필요 지출·자유 지출·저축 금액을 계산합니다.
    고정비를 알려 주면 그 금액을 반영해 다시 나눕니다. 일반적인 예산 원칙 안내용입니다.

    Args:
        monthly_income: 한 달 실수령 수입(원). 예: 1040000
        fixed_costs: 월세·통신비·교통비 같은 한 달 고정비 합계(원). 모르면 생략
    """
    if monthly_income <= 0:
        return "한 달 수입은 0보다 커야 합니다. 먼저 calc_alba_pay 로 실수령액을 계산하거나 사용자에게 물어보세요."
    need, want, save = monthly_income * 0.5, monthly_income * 0.3, monthly_income * 0.2
    lines = [f"[50/30/20 기준] 수입 {_won(monthly_income)}",
             f"- 필요 지출(50%) {_won(need)} · 자유 지출(30%) {_won(want)} · 저축·비상금(20%) {_won(save)}"]
    if fixed_costs is not None:
        if fixed_costs >= monthly_income:
            lines.append(f"⚠ 고정비 {_won(fixed_costs)}이 수입 이상입니다. 고정비를 줄이거나 수입을 늘릴 방법부터 찾아야 합니다.")
        elif fixed_costs > need:
            want_adj = max(monthly_income - fixed_costs - save, 0)
            lines.append(f"[고정비 반영] 고정비 {_won(fixed_costs)}이 50%를 넘습니다 → 저축 20% {_won(save)}을 먼저 지키면 "
                         f"자유 지출은 {_won(want_adj)}으로 줄여야 합니다.")
        else:
            lines.append(f"[고정비 반영] 고정비 {_won(fixed_costs)} → 필요 지출 안에서 {_won(need - fixed_costs)}이 남습니다 "
                         f"(식비·생필품 등).")
    lines.append(f"[참고] 비상금 목표: 우선 1개월 생활비, 장기적으로 3~6개월치. 저축액 {_won(save)} 중 일부를 비상금 통장에.")
    return "\n".join(lines)


ALL_TOOLS = [search_guide, calc_alba_pay, calc_savings, compare_savings_products, plan_budget]
