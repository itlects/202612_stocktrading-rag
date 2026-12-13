"""발표자료(docs/presentation.pptx) 생성 스크립트. 사용: python tools/make_presentation.py"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SHOT = ROOT / "docs" / "screenshots"
NAVY, RED, GRAY, LIGHT, WHITE = (RGBColor(0x1F, 0x2A, 0x44), RGBColor(0xD6, 0x27, 0x28),
                                 RGBColor(0x55, 0x5B, 0x66), RGBColor(0xF2, 0xF4, 0xF7), RGBColor(255, 255, 255))
FONT = "맑은 고딕"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
W, H = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, lines, size=18, color=GRAY, bold=False, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        b = bold
        if isinstance(line, tuple):
            line, b = line
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold, r.font.name = Pt(size), b, FONT
        r.font.color.rgb = color
        p.alignment = align
        p.space_after = Pt(6)
    return tb


def header(title, num):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(1.05))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    text(s, Inches(0.5), Inches(0.2), Inches(11.5), Inches(0.8), title, 28, WHITE, True)
    text(s, Inches(12.2), Inches(7.0), Inches(1), Inches(0.4), f"{num}", 12, GRAY, align=PP_ALIGN.RIGHT)
    return s


def box(slide, x, y, w, h, label, fill=LIGHT, color=NAVY, size=15):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.fill.solid(); shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = NAVY
    tf = shp.text_frame; tf.word_wrap = True
    for i, line in enumerate(label.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = line
        r.font.size, r.font.name, r.font.bold = Pt(size if i == 0 else size - 3), FONT, i == 0
        r.font.color.rgb = color
    return shp


def arrow(slide, x, y, w=Inches(0.45), h=Inches(0.35), down=False):
    a = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW if down else MSO_SHAPE.RIGHT_ARROW, x, y, w, h)
    a.fill.solid(); a.fill.fore_color.rgb = RED; a.line.fill.background()


def picture(slide, path, x, y, max_w, max_h):
    iw, ih = Image.open(path).size
    scale = min(max_w / iw, max_h / ih)
    slide.shapes.add_picture(str(path), x, y, Emu(int(iw * scale)), Emu(int(ih * scale)))


def table(slide, x, y, w, rows, col_w, size=13, row_h=Inches(0.42)):
    t = slide.shapes.add_table(len(rows), len(rows[0]), x, y, w, row_h * len(rows)).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = cw
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size, r.font.name, r.font.bold = Pt(size), FONT, i == 0
                    r.font.color.rgb = WHITE if i == 0 else GRAY
            c.fill.solid(); c.fill.fore_color.rgb = NAVY if i == 0 else (LIGHT if i % 2 else WHITE)
    return t


# 1. 표지
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
text(s, Inches(0.8), Inches(2.0), Inches(11.5), Inches(1.2), "stockrag: 뉴스·공시 RAG로 만드는\nSK하이닉스 급등락 경고 자동화 도구", 38, WHITE, True)
text(s, Inches(0.8), Inches(3.9), Inches(11.5), Inches(0.6), "LLM 코딩 에이전트(Claude Code)로 구현한 뉴스 스크래핑 · 동향 분석 · 알림 CLI", 20, RGBColor(0xC9, 0xD1, 0xE0))
text(s, Inches(0.8), Inches(5.4), Inches(11.5), Inches(1.2),
     ["인공지능 세미나 특론 기말과제 · 2026년 12월", "github.com/itlects/202612_stocktrading-rag"], 16, RGBColor(0xC9, 0xD1, 0xE0))

# 2. 기획 의도
s = header("1. 기획 의도", 2)
text(s, Inches(0.6), Inches(1.4), Inches(6.3), Inches(5.5), [
    ("문제", True),
    "• 2026년 SK하이닉스: 248거래일 중 94일(38%)이 ±5% 이상 급등락",
    "• 급락 전에는 잠정실적 공시, 증권사 리포트, '급락 원인' 기사가 먼저 나옴",
    "• 개인 투자자가 매일 장 마감 후 문서를 찾아 읽고 판단하기는 어려움",
    ("목표", True),
    "• 매일 최근 3일 문서를 자동 검색 → LLM이 긍정/부정 판단 → 경고 알림",
    "• 1년치 실제 주가로 백테스트해 경고가 손실을 줄였는지 검증",
    "• 딥러닝 과제(Colab·Drive·GPU·API 키 필요)를 누구나 바로 실행하는 CLI로 재구성",
], 17)
box(s, Inches(7.4), Inches(1.6), Inches(5.3), Inches(1.4), "과제 예시 주제와의 연결\n웹 트렌드·뉴스 스크래핑 → 키워드 동향 분석 → 알림", size=18)
box(s, Inches(7.4), Inches(3.3), Inches(5.3), Inches(1.4), "현업·일상 자동화 포인트\n장 마감 후 '읽고 판단하는' 반복 업무를 명령 한 줄로", size=18)
box(s, Inches(7.4), Inches(5.0), Inches(5.3), Inches(1.4), "재현성\n샘플 데이터 포함 · 인터넷/키 없이 pip install 후 즉시 실행", size=18)

# 3. 시스템 구조
s = header("2. 시스템 구조", 3)
y = Inches(1.6); bw, bh = Inches(2.15), Inches(1.35)
steps = [("수집", "news.csv 샘플\n+ Google 뉴스 RSS"), ("청크·필터", "500자 청크\nt-3일 < 공개일 ≤ t"),
         ("검색 (R)", "BM25 Top-3\n한국어 2-gram"), ("판단 (G)", "LLM(Qwen/Ollama)\n또는 감성 사전"),
         ("포지션·경고", "부정 → 5거래일 현금\n콘솔·파일·Slack")]
for i, (a, b) in enumerate(steps):
    x = Inches(0.45) + i * (bw + Inches(0.42))
    box(s, x, y, bw, bh, f"{a}\n{b}", size=16)
    if i < len(steps) - 1:
        arrow(s, x + bw + Inches(0.0), y + Inches(0.5), w=Inches(0.42))
box(s, Inches(9.6), Inches(3.4), Inches(3.3), Inches(1.1), "백테스트\n누적수익률 · MDD · 폭락 회피율", fill=RGBColor(0xFD, 0xEC, 0xEC), size=15)
arrow(s, Inches(11.0), Inches(3.0), w=Inches(0.35), h=Inches(0.4), down=True)
text(s, Inches(0.5), Inches(3.4), Inches(8.8), Inches(3.6), [
    ("모듈 구성 (stockrag/)", True),
    "cli.py: search · signals · alert · alerts · backtest · collect 명령",
    "data.py: 샘플 데이터 로딩, 청크 분할    retriever.py: 의존성 없는 BM25",
    "labeler.py: rule / ollama / cached 라벨러    pipeline.py: 신호·포지션·백테스트·경고",
    "notify.py: 경고 전송(키는 환경변수)    collect.py: RSS 수집(선택)",
    ("품질 장치", True),
    "pytest 7개(미래정보 누수 방지, 보고서 수치 재현 등) + GitHub Actions CI",
], 15)

# 4. LLM 활용
s = header("3. LLM 활용: Claude Code로 개발한 과정", 4)
text(s, Inches(0.6), Inches(1.35), Inches(6.2), Inches(5.6), [
    ("개발 방식", True),
    "1) 과제 지시문을 붙여넣고 요구사항·감점 위험 검토 요청",
    "2) 기존 딥러닝 노트북 3개와 Drive 결과 CSV를 읽혀 핵심 로직 추출",
    "3) Colab·Drive·API 키 의존을 없앤 패키지 구조로 재작성 지시",
    "4) 실행 → 오류·출력 확인 → 수정 반복, 테스트로 수치 재현 확인",
    "5) README, 실행 화면 캡처, 발표자료 생성까지 자동화",
    ("두 곳에서 LLM을 사용", True),
    "• 개발 도구: Claude Code (코드 생성·디버깅·문서화)",
    "• 서비스 내부: Qwen2.5-1.5B (근거 문서 → 긍정/중립/부정 판단)",
], 16)
box(s, Inches(7.1), Inches(1.4), Inches(5.7), Inches(5.6),
    "핵심 프롬프트\n"
    "\"딥러닝 기말과제를 재활용해서 Colab·Drive·API 키 없이\n샘플 CSV로 바로 돌아가는 Python CLI로 만들어 줘\"\n\n"
    "\"API 키나 개인 Drive 경로는 절대 커밋하지 마\"\n\n"
    "\"cached 신호로 백테스트했을 때 보고서 수치\n(+192.3%, MDD −53.0%)가 나오는지 테스트로 확인해\"\n\n"
    "\"실행 화면은 실제 CLI 출력으로 캡처해\"\n\n"
    "LLM 라벨러 프롬프트: \"문서만 근거로 다음 거래일 방향을\n'긍정','중립','부정' 중 하나로 판단하고 이유를 붙이세요\"", size=15)

# 5. 디버깅
s = header("4. 디버깅 · 문제 해결 과정", 5)
table(s, Inches(0.5), Inches(1.35), Inches(12.3), [
    ["문제", "원인", "해결"],
    ["Colab에서만 실행됨", "Drive 마운트, OpenDART 키 파일 의존", "sample_data + 환경변수 경로로 독립 실행"],
    ["백테스트 과대평가 위험", "그날 이후 기사까지 검색 (미래 정보 누수)", "날짜 필터(until, 3일) + 누수 방지 테스트"],
    ["한국어 검색 누락", "'영업이익은'처럼 조사가 붙음", "단어 + 음절 2-gram 토큰"],
    ["rank_bm25 의존", "오프라인·설치 실패 가능", "numpy로 BM25 직접 구현"],
    ["LLM 출력 파싱 오류", "1.5B 모델이 라벨을 섞어 출력", "첫 등장 라벨만 정규식 추출, 없으면 중립"],
    ["LLM 판단 오류", "호재 리포트를 '부정'으로 (정확도 약 40%)", "감성 사전 rule 라벨러 추가해 비교"],
    ["캡처 한글·기호 깨짐", "폰트에 한글/→/⚠ 글리프 없음", "나눔고딕코딩 + 문자별 폰트 대체 렌더러"],
    ["뉴스 수집 403", "개발 샌드박스가 외부 사이트 차단", "예외 처리 후 샘플로 계속, 더미 RSS로 테스트"],
], [Inches(3.0), Inches(4.6), Inches(4.7)], size=14, row_h=Inches(0.6))

# 6. 실행 결과: 경고
s = header("5. 실행 결과 ①  검색과 급락 경고", 6)
picture(s, SHOT / "01_search.png", Inches(0.4), Inches(1.25), Inches(8.0), Inches(2.95))
picture(s, SHOT / "02_alert.png", Inches(0.4), Inches(4.3), Inches(8.0), Inches(3.1))
text(s, Inches(8.7), Inches(4.4), Inches(4.3), Inches(3.0), [
    ("python -m stockrag alert", True),
    "7/15 장 마감 후 '부정' 경고 → 다음 날 −11.53% 폭락 회피",
    "10/29 경고 → 다음 날 −8.25% 회피",
    "근거 문서와 판단 이유를 함께 보여 줘 사용자가 검증 가능",
], 15)
text(s, Inches(8.7), Inches(1.4), Inches(4.3), Inches(2.6), [
    ("python -m stockrag search", True),
    "질문과 관련된 근거 문서를 날짜·언론사·점수와 함께 Top-3로 보여 줌",
], 15)

# 7. 실행 결과: 백테스트
s = header("6. 실행 결과 ②  백테스트 (248거래일)", 7)
picture(s, SHOT / "backtest.png", Inches(0.4), Inches(1.25), Inches(7.6), Inches(3.2))
picture(s, SHOT / "04_backtest.png", Inches(0.4), Inches(4.55), Inches(7.6), Inches(2.5))
table(s, Inches(8.3), Inches(1.4), Inches(4.7), [
    ["전략", "누적", "MDD", "폭락 회피"],
    ["매수 후 보유", "+135.7%", "−65.3%", "0/41"],
    ["RAG+Qwen", "+192.3%", "−53.0%", "14/41"],
    ["RAG+감성사전", "+260.0%", "−55.8%", "8/41"],
], [Inches(1.6), Inches(1.05), Inches(1.0), Inches(1.05)], size=13)
text(s, Inches(8.3), Inches(3.8), Inches(4.7), Inches(3.4), [
    "• RAG+Qwen 결과는 딥러닝 보고서 수치를 그대로 재현 (pytest로 자동 확인)",
    "• 두 전략 모두 MDD를 10%p 이상 줄임",
    "• 단, 거래비용 미반영·1종목 1년 표본 → '경향' 수준, 투자 권유 아님",
], 14)

# 8. 결론
s = header("7. 결론과 향후 과제", 8)
text(s, Inches(0.6), Inches(1.4), Inches(6.2), Inches(5.5), [
    ("성과", True),
    "• 노트북 3개(Colab/GPU/API 키) → pip 한 번으로 실행되는 CLI",
    "• 6개 명령, 3종 라벨러, 경고 전송(콘솔·파일·Slack), 백테스트",
    "• 테스트 7개 + GitHub Actions CI로 재현성 확보",
    "• Claude Code로 분석·구현·디버깅·문서화를 한 흐름으로 진행",
    ("한계", True),
    "• 큰 변동일의 63%는 직전 3일 근거 문서가 없음",
    "• 1.5B LLM은 '기대치 대비 결과'를 읽지 못함",
], 17)
text(s, Inches(7.1), Inches(1.4), Inches(5.8), Inches(5.5), [
    ("다음 단계", True),
    "• collect를 매일 스케줄 실행해 문서량 확대",
    "• 더 큰 LLM + 컨센서스 수치를 주는 프롬프트, 다수결 판단",
    "• 거래비용 반영, 여러 종목으로 확장",
    ("저장소", True),
    "github.com/itlects/202612_stocktrading-rag",
    "README: 실행 방법 · 핵심 프롬프트 · 문제 해결 기록",
], 17)

out = ROOT / "docs" / "presentation.pptx"
prs.save(out)
print("saved", out, len(prs.slides), "slides")
