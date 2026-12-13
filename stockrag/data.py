"""샘플 데이터(주가·뉴스·LLM 신호) 로딩과 문서 청크 분할."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = Path(os.environ.get("STOCKRAG_DATA_DIR", ROOT / "sample_data"))


def load_prices(data_dir: Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """일별 OHLCV를 읽고 수익률(%) 열을 붙인다."""
    df = pd.read_csv(Path(data_dir) / "prices.csv", parse_dates=["Date"]).set_index("Date").sort_index()
    df["Return"] = df["Close"].pct_change().fillna(0) * 100
    return df


def load_news(data_dir: Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """뉴스/공시 문서. 열: doc_id, date, source, press, title, body"""
    df = pd.read_csv(Path(data_dir) / "news.csv", parse_dates=["date"])
    extra = Path(data_dir) / "collected_news.csv"      # collect 명령으로 수집한 기사가 있으면 합친다
    if extra.exists():
        df = pd.concat([df, pd.read_csv(extra, parse_dates=["date"])], ignore_index=True)
        df = df.drop_duplicates("title")
    return df.sort_values("date").reset_index(drop=True)


def load_cached_signals(data_dir: Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """딥러닝 과제에서 Qwen2.5-1.5B-Instruct로 미리 만든 일별 신호."""
    return pd.read_csv(Path(data_dir) / "llm_signals_qwen.csv", parse_dates=["date"])


def chunk_text(text: str, size: int = 500, overlap: int = 100) -> list[str]:
    """단락 단위로 묶어 size자 안팎의 청크를 만든다 (겹침 overlap자)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", str(text)) if len(p.strip()) > 20]
    chunks, buf = [], ""
    for p in paras:
        while len(p) > size:
            chunks.append((buf + " " + p[:size]).strip())
            buf = ""
            p = p[size - overlap:]
        if len(buf) + len(p) > size and buf:
            chunks.append(buf.strip())
            buf = buf[-overlap:]
        buf += "\n" + p
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def build_corpus(news: pd.DataFrame) -> pd.DataFrame:
    """문서를 청크로 나눈 검색용 코퍼스. 짧은 문서는 청크 1개(doc_id 그대로)."""
    rows = []
    for r in news.itertuples():
        text = f"{r.title}\n\n{r.body}"
        parts = chunk_text(text) or [text]
        for i, c in enumerate(parts):
            cid = r.doc_id if len(parts) == 1 else f"{r.doc_id}_{i:03d}"
            rows.append({"chunk_id": cid, "doc_id": r.doc_id, "date": r.date, "source": r.source,
                         "press": r.press, "title": r.title, "text": c})
    return pd.DataFrame(rows)
