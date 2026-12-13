"""검색된 근거 문서로 다음 거래일 방향(긍정/중립/부정)을 판단한다.

- rule  : 금융 감성 사전 기반 (오프라인, 의존성 없음, 기본값)
- ollama: 로컬 LLM(Ollama, 기본 qwen2.5:1.5b) 호출. 실패하면 rule로 대체
- cached: 딥러닝 과제에서 Qwen2.5-1.5B-Instruct로 미리 만든 신호를 재사용
"""
from __future__ import annotations

import os
import re

POS = ["사상 최대", "사상최대", "역대 최대", "역대 최고", "최대 실적", "웃돌", "상회", "상향", "반등", "매수",
       "장기공급계약", "장기계약", "주주환원", "자사주", "소각", "배당", "호황", "선두", "급등", "상승", "과도했을"]
NEG = ["급락", "폭락", "하락", "하회", "못 미쳤", "우려", "매도", "신저가", "규제", "지연", "리스크",
       "정점", "약세", "불확실", "의문", "이탈", "가격 하락", "공급 확대", "차익 실현"]

PROMPT = (
    "당신은 주식 애널리스트입니다. 아래는 SK하이닉스 관련 최근 3일 문서입니다.\n"
    "문서만 근거로, 다음 거래일 주가 방향을 '긍정', '중립', '부정' 중 하나로 판단하고 "
    "한 문장 이유를 붙이세요. 형식: <라벨> 근거: <이유>\n\n{docs}"
)


def rule_label(texts: list[str]) -> tuple[str, str]:
    joined = " ".join(texts)
    pos = [w for w in POS if w in joined]
    neg = [w for w in NEG if w in joined]
    score = len(pos) - len(neg)
    label = "긍정" if score >= 2 else "부정" if score <= -2 else "중립"
    reason = f"긍정어 {len(pos)}개({', '.join(pos[:4])}) vs 부정어 {len(neg)}개({', '.join(neg[:4])})"
    return label, reason


def ollama_label(texts: list[str]) -> tuple[str, str]:
    import requests  # 선택 의존성: rule만 쓸 때는 필요 없다

    url = os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate"
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
    docs = "\n\n".join(f"[{i + 1}] {t[:600]}" for i, t in enumerate(texts))
    try:
        res = requests.post(url, json={"model": model, "prompt": PROMPT.format(docs=docs), "stream": False,
                                       "options": {"temperature": 0}}, timeout=120)
        out = res.json().get("response", "").strip()
    except Exception as e:  # 서버가 없으면 규칙 기반으로 대체
        label, reason = rule_label(texts)
        return label, f"[LLM 호출 실패 → 규칙 기반 대체: {type(e).__name__}] {reason}"
    # 디버깅 중 발견: 소형 모델은 '긍정/부정'을 문장 중간에 쓰거나 둘 다 쓰는 경우가 있어 첫 등장 라벨만 쓴다
    m = re.search(r"(긍정|중립|부정)", out)
    return (m.group(1) if m else "중립"), out[:200]


def label(texts: list[str], mode: str = "rule") -> tuple[str, str]:
    if not texts:
        return "없음", "최근 3일 안에 근거 문서 없음"
    if mode == "ollama":
        return ollama_label(texts)
    return rule_label(texts)


__all__ = ["label", "rule_label", "ollama_label", "PROMPT"]
