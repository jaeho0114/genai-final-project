"""화면 디자인만 담당 — 차분한 밝은 테마. 기능 코드와 분리해 둔다 (app.py 가 불러 씀).

구성: ① Gradio 기본 테마 ② 헤더 HTML · 상태 표시줄 ③ CSS(여백·색 조금만 다듬기) ④ 밝은 화면 고정 JS
"""
import gradio as gr

# ① 기본 테마 — 글꼴과 색. 강조색은 하나(초록 계열)만 쓴다.
THEME = gr.themes.Soft(
    primary_hue="emerald",
    neutral_hue="slate",
    radius_size="md",
    font=[gr.themes.GoogleFont("Noto Sans KR"), "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "monospace"],
).set(
    # 바탕은 진한 회색, 대화창·입력창·로그는 흰 카드 + 테두리 → 경계가 잘 보이게
    body_background_fill="#dfe5ec",
    block_background_fill="#ffffff",
    block_border_width="1px",
    block_border_color="#b8c4d2",
    block_shadow="0 1px 3px rgba(15, 23, 42, 0.10)",
    input_background_fill="#ffffff",
    input_border_color="#b8c4d2",
    input_border_color_focus="#059669",
    # 버튼: 진한 초록 / 흰 바탕 + 테두리
    button_primary_background_fill="#059669",
    button_primary_background_fill_hover="#047857",
    button_primary_text_color="#ffffff",
    button_secondary_background_fill="#ffffff",
    button_secondary_background_fill_hover="#f1f5f9",
    button_secondary_border_color="#b8c4d2",
)

HEAD = ""

# ④ 항상 밝은 화면으로 (컴퓨터가 다크 모드여도 같은 모양으로 보이게)
FORCE_LIGHT_JS = "() => { document.body.classList.remove('dark'); }"

# ② 헤더 — 제목, 한 줄 설명, 안내
HEADER_HTML = """
<div class="app-header">
  <h1>💸 알바머니 도우미</h1>
  <p class="app-sub">알바비 계산 · 적금 상품 안내 · 노동·금융 문서 검색</p>
  <p class="app-note">적금 상품은 금융감독원 공시 자료(은행 적금) 기준이에요. 가입 권유나 법률·금융 자문이 아닌 정보 안내이며, 개인정보는 입력하지 마세요.</p>
</div>
"""


def status_html(ok, text):
    """서버 상태 표시줄 (초록 점 = 정상, 빨간 점 = 문제)"""
    cls = "ok" if ok else "bad"
    return f'<div class="app-status {cls}"><span class="dot"></span>{text}</div>'


# ③ CSS ─────────────────────────────────────────────────────────────
CSS = r"""
.gradio-container { max-width: 1180px !important; margin: 0 auto !important; }   /* 가운데 정렬 */
footer { opacity: 0.5; }

/* 헤더 */
.app-header { padding: 8px 4px 4px; }
.app-header h1 { margin: 0 0 4px !important; font-size: 28px !important; font-weight: 700 !important; }
.app-sub { margin: 0 !important; color: #334155; font-size: 15px; }
.app-note { margin: 6px 0 0 !important; color: #64748b; font-size: 13px; }

/* 상태 표시줄 */
.app-status { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: #475569;
  padding: 4px 10px; border: 1px solid #e2e8f0; border-radius: 999px; background: #fff; }
.app-status .dot { width: 8px; height: 8px; border-radius: 50%; }
.app-status.ok .dot { background: #10b981; }
.app-status.bad .dot { background: #ef4444; }

/* 패널 제목 */
.panel-title { font-size: 14px; font-weight: 600; color: #334155; padding: 2px 2px 6px; }

/* 제목·상태줄 같은 글자 칸은 카드 없이 바탕에 바로 */
.html-container, .prose { background: transparent !important; }
div:has(> .html-container) { background: transparent !important; border: none !important; box-shadow: none !important; }

/* 대화 말풍선 — 내 질문은 연한 초록, 답은 흰색 + 테두리 */
#chat .message.user { background: #d1fae5 !important; border: 1px solid #6ee7b7 !important; }
#chat .message.bot { background: #ffffff !important; border: 1px solid #cbd5e1 !important; }

/* 실행 로그 — 고정폭 글꼴, 옅은 회색 종이 */
#syslog textarea { font-family: 'JetBrains Mono', monospace !important; font-size: 12.5px !important;
  line-height: 1.55 !important; background: #f8fafc !important; }

/* 라벨 숨김 (패널 제목을 따로 단다) */
#chat .label-wrap, #syslog label > span, #prompt label > span { display: none !important; }

@media (max-width: 760px) {
  .app-header h1 { font-size: 22px !important; }
  .app-sub, .app-note { word-break: keep-all; }
}
"""
