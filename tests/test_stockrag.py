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


def test_parse_naver_chart_fixture():
    from stockrag.daily import parse_naver_chart
    df = parse_naver_chart((FIX / "naver_chart.xml").read_text(encoding="utf-8"))
    assert list(df["Close"]) == [1268000, 1290000]
    assert df["Date"].iloc[1] == pd.Timestamp("2026-12-07")


def test_daily_record_and_notion_payload():
    from stockrag.daily import daily_record
    from stockrag.notion import push, to_properties
    eng = Engine.load()
    rec = daily_record(eng, "2026-07-15", eng.signals("cached"))
    assert rec["signal"] == "부정" and rec["recommendation"] == "현금 전환"
    assert rec["next_return_pct"] == -11.53
    props = to_properties(rec)
    assert props["이상 여부"]["select"]["name"] in ("정상", "급등", "급락", "거래량 급증")

    class Fake:                                   # 네트워크 없이 노션 API 호출 형태만 검증
        def __init__(self): self.calls = []
        def _r(self, data):
            r = type("R", (), {})(); r.raise_for_status = lambda: None; r.json = lambda: data; return r
        def post(self, url, **kw):
            self.calls.append(("post", url, kw["json"]))
            return self._r({"results": []} if url.endswith("/query") else {"url": "https://notion.so/x"})
        def patch(self, url, **kw):
            self.calls.append(("patch", url, kw["json"])); return self._r({"url": "u"})
    s = Fake()
    assert push(rec, token="t", database_id="db", session=s) == "https://notion.so/x"
    assert s.calls[1][2]["parent"] == {"database_id": "db"}


def test_data_dir_accepted_after_subcommand(tmp_path, capsys):
    from stockrag.cli import main
    import shutil
    from stockrag.data import DEFAULT_DATA_DIR
    for f in ("prices.csv", "news.csv", "llm_signals_qwen.csv"):
        shutil.copy(DEFAULT_DATA_DIR / f, tmp_path / f)
    assert main(["alerts", "2026-07-01", "2026-07-31", "--data-dir", str(tmp_path)]) == 0
    assert main(["--data-dir", str(tmp_path), "alerts", "2026-07-01", "2026-07-31"]) == 0


def test_daily_fetch_into_new_folder(tmp_path, monkeypatch):
    """새 폴더에 daily --fetch: 네트워크가 실패해도 샘플로 시작해 끝까지 실행된다."""
    import stockrag.daily as d, stockrag.collect as c
    from stockrag.cli import main

    def boom(*a, **k):
        raise ConnectionError("offline")
    monkeypatch.setattr(d, "fetch_prices", boom)
    monkeypatch.setattr(c, "collect", boom)
    out = tmp_path / "live_data"
    assert main(["daily", "--fetch", "--data-dir", str(out)]) == 0
    assert (out / "prices.csv").exists()
