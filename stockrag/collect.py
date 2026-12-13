"""(선택) 실시간 뉴스 수집: Google 뉴스 RSS → sample_data/collected_news.csv

API 키가 필요 없고 표준 라이브러리 XML 파서만 쓴다. 네트워크가 없으면 샘플 데이터만으로 동작한다.
"""
from __future__ import annotations

import email.utils
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

import pandas as pd

RSS = "https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"


def parse_rss(xml_text: str) -> pd.DataFrame:
    root = ET.fromstring(xml_text)
    rows = []
    for k, it in enumerate(root.iter("item")):
        title = (it.findtext("title") or "").strip()
        press = (it.findtext("source") or "").strip()
        if press and title.endswith(" - " + press):
            title = title[: -len(press) - 3]
        desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
        pub = it.findtext("pubDate")
        date = email.utils.parsedate_to_datetime(pub).date() if pub else None
        rows.append({"doc_id": f"G{k + 1:03d}", "date": pd.Timestamp(date), "source": "news",
                     "press": press, "title": title, "body": re.sub(r"\s+", " ", desc).strip() or title})
    return pd.DataFrame(rows)


def collect(query: str, out: Path, limit: int = 30) -> pd.DataFrame:
    import requests

    res = requests.get(RSS.format(q=quote(query)), timeout=20, headers={"User-Agent": "stockrag/1.0"})
    res.raise_for_status()
    df = parse_rss(res.text).head(limit)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")
    return df
