"""분석 결과를 노션 데이터베이스에 '거래일 = 페이지 1개'로 저장한다.

환경변수 (코드·저장소에 키를 넣지 않는다)
  NOTION_TOKEN        노션 내부 통합(Integration) 시크릿
  NOTION_DATABASE_ID  '일일 주가 이상 탐지' 데이터베이스 ID (통합에 페이지 연결 필요)
같은 거래일 페이지가 이미 있으면 새로 만들지 않고 속성만 갱신한다(다음날 결과 채우기 등).
"""
from __future__ import annotations

import os

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"


def _txt(s: str) -> list[dict]:
    s = str(s or "")
    return [{"type": "text", "text": {"content": s[i:i + 1900]}} for i in range(0, len(s), 1900)][:10]


def to_properties(rec: dict) -> dict:
    props = {
        "거래일": {"title": _txt(rec["title"])},
        "날짜": {"date": {"start": rec["date"]}},
        "종가": {"number": rec["close"]},
        "등락률(%)": {"number": rec["return_pct"]},
        "거래량": {"number": rec["volume"]},
        "거래량 배수": {"number": rec["vol_ratio"]},
        "이상 여부": {"select": {"name": rec["anomaly"]}},
        "RAG 신호": {"select": {"name": rec["signal"]}},
        "권고": {"select": {"name": rec["recommendation"]}},
        "경고 메시지": {"rich_text": _txt(rec["message"])},
        "근거 문서": {"rich_text": _txt("\n".join(rec["docs"]))},
        "판단 이유": {"rich_text": _txt(rec["reason"])},
        "데이터 출처": {"rich_text": _txt(rec.get("source", "stockrag"))},
    }
    if rec.get("next_return_pct") is not None:
        props["다음날 결과(%)"] = {"number": rec["next_return_pct"]}
    return props


def to_children(rec: dict) -> list[dict]:
    blocks = [
        {"type": "heading_2", "heading_2": {"rich_text": _txt("장 마감 후 분석 결과")}},
        {"type": "code", "code": {"language": "plain text", "rich_text": _txt(rec["alert_text"])}},
        {"type": "heading_3", "heading_3": {"rich_text": _txt("근거 문서 (BM25 Top-3, 최근 3일)")}},
    ]
    for d in rec["docs"] or ["최근 3일 안에 근거 문서 없음"]:
        blocks.append({"type": "bulleted_list_item", "bulleted_list_item": {"rich_text": _txt(d)}})
    blocks.append({"type": "paragraph", "paragraph": {"rich_text": _txt(
        "이상 기준: |등락률| ≥ 5% 또는 거래량이 직전 20거래일 평균의 2배 이상. 투자 권유가 아닙니다.")}})
    return blocks


def push(rec: dict, token: str | None = None, database_id: str | None = None, session=None) -> str:
    """페이지를 만들거나(없을 때) 갱신하고 URL을 돌려준다."""
    token = token or os.environ.get("NOTION_TOKEN")
    database_id = database_id or os.environ.get("NOTION_DATABASE_ID")
    if not token or not database_id:
        raise RuntimeError("NOTION_TOKEN, NOTION_DATABASE_ID 환경변수를 설정하세요.")
    if session is None:
        import requests
        session = requests.Session()
    h = {"Authorization": f"Bearer {token}", "Notion-Version": VERSION, "Content-Type": "application/json"}
    q = session.post(f"{API}/databases/{database_id}/query", headers=h, timeout=20,
                     json={"filter": {"property": "날짜", "date": {"equals": rec["date"]}}, "page_size": 1})
    q.raise_for_status()
    found = q.json().get("results", [])
    if found:
        r = session.patch(f"{API}/pages/{found[0]['id']}", headers=h, timeout=20,
                          json={"properties": to_properties(rec)})
    else:
        r = session.post(f"{API}/pages", headers=h, timeout=20,
                         json={"parent": {"database_id": database_id}, "properties": to_properties(rec),
                               "children": to_children(rec)})
    r.raise_for_status()
    return r.json().get("url", "")
