from pathlib import Path

import pandas as pd

from stockrag.collect import parse_rss
from stockrag.data import chunk_text
from stockrag.labeler import rule_label
from stockrag.pipeline import Engine
from stockrag.retriever import BM25, tokenize

FIX = Path(__file__).parent / "fixtures"


def test_tokenize_bigram():
    assert "영업" in tokenize("영업이익은")


def test_bm25_ranks_relevant_doc_first():
    bm = BM25(["HBM 매출 증가", "환율 상승으로 급락", "주주총회 개최"])
    assert bm.top_k("급락 원인", 1)[0][0] == 1


def test_chunk_text_respects_size():
    text = "\n\n".join(["가" * 300] * 5)
    assert all(len(c) <= 700 for c in chunk_text(text))


def test_rule_label_direction():
    assert rule_label(["주가 급락, 신저가 우려와 매도 확대"])[0] == "부정"
    assert rule_label(["사상 최대 실적, 전망치 상회, 목표주가 상향"])[0] == "긍정"


def test_no_lookahead_in_search():
    eng = Engine.load()
    t = pd.Timestamp("2026-04-22")
    hits = eng.search("영업이익", k=5, until=t)
    assert (hits["date"] <= t).all()


def test_cached_backtest_matches_report():
    eng = Engine.load()
    res = eng.backtest(eng.signals("cached"))
    assert res["RAG신호"]["누적수익률_%"] == 192.3      # report.md 수치 재현
    assert res["매수후보유"]["누적수익률_%"] == 135.7


def test_parse_rss_fixture():
    df = parse_rss((FIX / "sample_rss.xml").read_text(encoding="utf-8"))
    assert len(df) == 2 and df.loc[0, "press"] == "더미뉴스"
    assert not df.loc[0, "title"].endswith("더미뉴스")
