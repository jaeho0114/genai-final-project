"""LLM 없이 돌리는 테스트 — 도구 계산값, 가드, RAG 검색, 개인정보 가림.

실행: python tests/test_offline.py   (또는 pytest)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tools
import tools.alba_tools
from core import guards
from rag import Retriever


def test_pay_basic():
    out = tools.calc_alba_pay.invoke({"hourly_wage": 10320, "hours_per_week": 20})
    assert "기본급 206,400원" in out
    assert "주휴수당 41,280원" in out            # (20/40) × 8 × 10,320
    assert "= 247,680원" in out
    assert "세전 1,076,228원" in out              # 247,680 × 365/7/12


def test_pay_tax_and_min_wage():
    out = tools.calc_alba_pay.invoke({"hourly_wage": 10320, "hours_per_week": 20, "tax_33": True})
    assert "실수령 약 1,040,712원" in out or "실수령 약 1,040,713원" in out
    low = tools.calc_alba_pay.invoke({"hourly_wage": 9000, "hours_per_week": 10})
    assert "주휴수당 0원 (주 15시간 미만)" in low and "최저시급" in low


def test_pay_juhyu_cap_and_absence():
    out = tools.calc_alba_pay.invoke({"hourly_wage": 10000, "hours_per_week": 45, "weeks": 1})
    assert "주휴수당 80,000원" in out             # 40시간 상한 → 8시간분
    out = tools.calc_alba_pay.invoke({"hourly_wage": 10320, "hours_per_week": 20, "full_attendance": False})
    assert "결근" in out


def test_savings():
    out = tools.calc_savings.invoke({"monthly_amount": 100000, "months": 12, "annual_rate": 4.5})
    assert "세전 이자 29,250원" in out            # 100,000 × 0.045/12 × 78
    assert "만기 실수령 약 1,224,745원" in out


def _product(name, rates, **kw):
    p = {"은행": "테스트은행", "상품명": name, "종류": "자유적금", "이자": "단리", "금리": rates,
         "월최소": None, "월최대": None, "나이최소": None, "나이최대": None, "특수납입": False,
         "가입대상": "개인", "우대조건": "-", "가입방법": "-", "비고": "-"}
    p.update(kw)
    return p


def test_compare_filters():
    """실제 상품은 달마다 바뀌므로 작은 가짜 표로 필터 규칙만 확인한다"""
    fake = {"출처": "테스트", "공시월": "2026년 11월", "조회일": "2026-12-05", "상품": [
        _product("청년적금", {"12": [3.0, 6.0]}, 나이최소=19, 나이최대=34),
        _product("보통적금", {"12": [3.0, 4.0]}, 월최대=500000),
        _product("짧은적금", {"6": [3.0, 5.0]}),
        _product("소액적금", {"12": [3.0, 5.0]}, 월최대=50000),
        _product("26주적금", {"12": [2.0, 7.0]}, 특수납입=True),
    ]}
    real, tools.alba_tools.PRODUCTS = tools.alba_tools.PRODUCTS, fake
    try:
        out = tools.compare_savings_products.invoke({"monthly_amount": 100000, "months": 12, "age": 22})
        assert "1. 테스트은행 청년적금" in out and "2. 테스트은행 보통적금" in out
        assert "기간 없음 1개" in out and "월 한도 밖 1개" in out and "매일·매주 넣는 방식 1개" in out
        assert "만기 약 1,232,994원" in out            # 10만원 × 12개월, 6% 단리, 이자소득세 15.4%
        assert "[⚠ 우대조건이 까다로운 상품" in out and "1번 테스트은행 청년적금: 세부 조건이 공시에 없음" in out
        out = tools.compare_savings_products.invoke({"monthly_amount": 100000, "months": 12, "age": 40})
        assert "청년적금" not in out.split("제외")[0] and "나이 조건 1개" in out
    finally:
        tools.alba_tools.PRODUCTS = real


def test_hard_conditions():
    """우대조건이 까다로운 상품을 따로 표시 — 우대폭 1%p 이상일 때만"""
    hc = tools.alba_tools.hard_conditions
    assert hc(_product("a", {}, 우대조건="급여이체 실적 1.0%p, 카드 사용 0.5%p"), 2.0, 3.5) == ["급여·소득 이체", "카드 실적"]
    assert hc(_product("b", {}, 우대조건="급여이체 0.3%p"), 3.0, 3.3) == []                  # 못 채워도 차이 작음
    assert hc(_product("c", {}, 우대조건="자동이체 1.0%p, 마케팅 동의 0.5%p"), 2.0, 3.5) == []  # 쉬운 조건
    assert hc(_product("d", {}, 우대조건="우대이율 최대 2.0%"), 2.0, 4.0) == ["세부 조건이 공시에 없음(은행 확인)"]


def test_fetch_parsers():
    """금융감독원 API 의 문장형 가입대상·한도에서 숫자 뽑기"""
    from tools.fetch_products import age_range, monthly_limits, won
    assert won("5백만") == 5_000_000 and won("1,000만") == 10_000_000 and won("1천") == 1000
    assert age_range("만19세~만34세 개인") == (19, 34)
    assert age_range("만 0세 이상 만 17세 미만의 실명의 내국인") == (0, 16)
    assert age_range("실명의 개인") == (None, None)
    assert monthly_limits("가입한도: 월 1만원 이상 50만원 이하") == (10000, 500000)
    assert monthly_limits("계좌당 가입 최저한도 : 10만원") == (100000, None)
    assert monthly_limits("1인당 분기별 3백만원 이내") == (None, None)      # 분기 한도는 월 한도가 아님


def test_value_guards():
    """사용자가 말하지 않은 시급·3.3% 공제로 계산하지 못하게 막는다."""
    assert guards.check_user_values("calc_alba_pay", {"hourly_wage": 10320}, "한 달 알바비 얼마야?")
    assert guards.check_user_values("calc_alba_pay", {"hourly_wage": 11000, "tax_33": True}, "시급 11000원에 주 18시간")
    assert guards.check_user_values("calc_alba_pay", {"hourly_wage": 11000, "tax_33": True}, "시급 11000원, 3.3% 떼") is None
    assert guards.check_user_values("calc_savings", {"monthly_amount": 100000}, "매달 10만원씩") is None


def test_unknown_money_tolerance():
    """암산한 금액(208,143원)이 상관없는 기본급(206,400원)과 비슷하다고 통과되면 안 된다. 반올림(약 104만원)은 통과."""
    evidence = "기본급 206,400원 ... 실수령 약 1,040,713원"
    assert guards.unknown_money("저축(20%): 약 208,143원", evidence) == [208143]
    assert guards.unknown_money("한 달 약 104만원이에요", evidence) == []


def test_rag_keyword():
    r = Retriever(use_embedding=False)
    top = r.search("주휴수당 받으려면 몇 시간 일해야 해?")[0][1]
    assert "주휴수당" in top["title"]
    assert r.search("오늘 서울 날씨 어때") == []   # 관련 문서 없음 → 빈 결과 (추측 금지 경로)


def test_mask_pii():
    text, n = guards.mask_pii("내 계좌 110-123-456789 이고 번호는 010-1234-5678, 주민번호 990101-1234567")
    assert n == 3 and "110-123" not in text and "1234567" not in text


if __name__ == "__main__":
    tools.alba_tools.retriever = Retriever(use_embedding=False)
    passed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
            passed += 1
    print(f"\n{passed}개 테스트 모두 통과")
