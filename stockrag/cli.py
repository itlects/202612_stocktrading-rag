"""명령행 진입점: python -m stockrag <명령> [옵션]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .data import DEFAULT_DATA_DIR
from .notify import send
from .pipeline import Engine


def _out(p: str) -> Path:
    path = Path(p)
    path.mkdir(parents=True, exist_ok=True)
    return path


def cmd_search(a, eng: Engine):
    until = pd.Timestamp(a.until) if a.until else None
    hits = eng.search(a.query, k=a.k, until=until)
    print(f"질문: {a.query}" + (f"  (기준일 {until.date()} 이전 문서만)" if until is not None else ""))
    for r, h in enumerate(hits.itertuples(), 1):
        print(f"\n[{r}] {h.chunk_id} | {h.date.date()} | {h.press} | score {h.score:.2f}")
        print(f"    {h.title}")
        print(f"    {h.text.split(chr(10))[-1][:80]} ...")


def cmd_signals(a, eng: Engine):
    sig = eng.signals(a.labeler)
    out = _out(a.out) / f"signals_{a.labeler}.csv"
    sig.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"신호 {len(sig)}일 생성 → {out}")
    print("라벨 분포:", sig["label"].value_counts().to_dict())


def cmd_alert(a, eng: Engine):
    sig = eng.signals(a.labeler)
    for d in a.date:
        send(eng.alert(d, sig), a.to_file)


def cmd_alerts(a, eng: Engine):
    sig = eng.signals(a.labeler)
    log = eng.alert_log(sig, a.start, a.end)
    print(f"[{a.start} ~ {a.end}] 경고·신호 이력 ({a.labeler})")
    print(log.to_string(index=False) if not log.empty else "신호 없음")


def cmd_backtest(a, eng: Engine):
    rows = {}
    for mode in a.labeler:
        res = eng.backtest(eng.signals(mode))
        rows[mode] = res
        print(f"\n■ 라벨러: {mode}   기간 {res['기간']}")
        print(f"  매수 후 보유 : 누적 {res['매수후보유']['누적수익률_%']:+.1f}%  MDD {res['매수후보유']['최대낙폭_%']:.1f}%")
        print(f"  RAG 신호 전략: 누적 {res['RAG신호']['누적수익률_%']:+.1f}%  MDD {res['RAG신호']['최대낙폭_%']:.1f}%")
        print(f"  현금 보유일 {res['현금일수']}일 | 폭락일 회피 {res['폭락일(<=-5%) 회피']} | 급등일 놓침 {res['급등일(>=+5%) 놓침']}")
    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(9, 3.6))
        first = next(iter(rows.values()))["equity"]
        ax.plot(first.index, first["buy_hold"], color="gray", label="Buy & Hold")
        for (mode, res), c in zip(rows.items(), ["#d62728", "#1f77b4", "#2ca02c"]):
            ax.plot(res["equity"].index, res["equity"]["rag"], color=c, label=f"RAG signal ({mode})")
        ax.set_title("SK hynix: RAG alert strategy vs Buy & Hold (growth of 1)")
        ax.grid(alpha=.3); ax.legend(); fig.tight_layout()
        out = _out(a.out) / "backtest.png"
        fig.savefig(out, dpi=130)
        print(f"\n그래프 저장 → {out}")


def cmd_collect(a, eng):
    from .collect import collect
    out = Path(a.data_dir or DEFAULT_DATA_DIR) / "collected_news.csv"
    try:
        df = collect(a.query, out, a.limit)
    except Exception as e:
        print(f"수집 실패({type(e).__name__}: {e}). 샘플 데이터만으로 계속 사용할 수 있습니다.")
        return 1
    print(f"{len(df)}건 수집 → {out}")
    print(df[["date", "press", "title"]].head(10).to_string(index=False))


def cmd_daily(a, eng: Engine):
    from .daily import daily_record, fetch_prices, last_trading_days
    if a.fetch:
        from .collect import collect
        from .data import DEFAULT_DATA_DIR
        d = Path(a.data_dir or DEFAULT_DATA_DIR)
        d.mkdir(parents=True, exist_ok=True)
        import shutil
        for f in ("prices.csv", "news.csv", "llm_signals_qwen.csv"):   # 새 폴더면 샘플 데이터로 시작
            if not (d / f).exists():
                shutil.copy(DEFAULT_DATA_DIR / f, d / f)
        try:
            print(f"시세 {fetch_prices(d)}일 추가 (네이버 금융)")
        except Exception as e:
            print(f"시세 받기 실패({type(e).__name__}: {e}) → 기존 prices.csv 사용")
        try:
            print(f"뉴스 {len(collect(a.query, d / 'collected_news.csv', 30))}건 수집 (Google 뉴스 RSS)")
        except Exception as e:
            print(f"뉴스 수집 실패({type(e).__name__}: {e}) → 기존 문서만 사용")
        eng = Engine.load(a.data_dir)
    sig = eng.signals(a.labeler)
    for t in last_trading_days(eng, a.date, a.days):
        rec = daily_record(eng, t, sig)
        rec["source"] = f"stockrag daily ({a.labeler}{', 실시간 시세' if a.fetch else ', 샘플 데이터'})"
        send(rec["alert_text"], a.to_file)
        print(f"   이상 여부: {rec['anomaly']} | 거래량 {rec['volume']:,}주, 배수 {rec['vol_ratio']:.2f} | 권고: {rec['recommendation']}")
        if a.to_notion:
            from .notion import push
            print(f"   노션 기록 → {push(rec)}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="stockrag", description="뉴스·공시 RAG 기반 SK하이닉스 급등락 경고 CLI")
    p.add_argument("--data-dir", default=None, help="데이터 폴더 (기본: sample_data/)")
    # 하위 명령 뒤에 써도 되도록 (예: daily --fetch --data-dir live_data). SUPPRESS라 앞에 쓴 값을 덮어쓰지 않는다
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-dir", default=argparse.SUPPRESS, help="데이터 폴더 (명령 앞이나 뒤 어디든 가능)")
    sub = p.add_subparsers(dest="cmd", required=True)
    lab = dict(choices=["rule", "ollama", "cached"], default="rule",
               help="rule=감성사전(오프라인), ollama=로컬 LLM, cached=과제에서 Qwen으로 만든 신호")

    s = sub.add_parser("search", parents=[common], help="질문으로 근거 문서 검색 (BM25)")
    s.add_argument("query"); s.add_argument("-k", type=int, default=3)
    s.add_argument("--until", help="이 날짜까지 공개된 문서만 검색 (YYYY-MM-DD)")
    s.set_defaults(fn=cmd_search)

    s = sub.add_parser("signals", parents=[common], help="거래일별 RAG 신호 CSV 생성")
    s.add_argument("--labeler", **lab); s.add_argument("--out", default="outputs")
    s.set_defaults(fn=cmd_signals)

    s = sub.add_parser("alert", parents=[common], help="특정 날짜 장 마감 후 경고 메시지")
    s.add_argument("date", nargs="+"); s.add_argument("--labeler", **lab)
    s.add_argument("--to-file", help="경고를 Markdown 파일에 덧붙여 저장")
    s.set_defaults(fn=cmd_alert)

    s = sub.add_parser("alerts", parents=[common], help="기간별 경고 이력")
    s.add_argument("start"); s.add_argument("end"); s.add_argument("--labeler", **lab)
    s.set_defaults(fn=cmd_alerts)

    s = sub.add_parser("backtest", parents=[common], help="신호 전략 vs 매수 후 보유 백테스트")
    s.add_argument("--labeler", nargs="+", default=["rule", "cached"], choices=["rule", "ollama", "cached"])
    s.add_argument("--plot", action="store_true"); s.add_argument("--out", default="outputs")
    s.set_defaults(fn=cmd_backtest)

    s = sub.add_parser("collect", parents=[common], help="(선택) Google 뉴스 RSS로 최신 기사 수집")
    s.add_argument("--query", default="SK하이닉스 주가"); s.add_argument("--limit", type=int, default=30)
    s.set_defaults(fn=cmd_collect)

    s = sub.add_parser("daily", parents=[common], help="장 마감 후 이상 탐지 기록 (선택: 실시간 시세·노션 저장)")
    s.add_argument("date", nargs="?", help="기준 거래일 (기본: 데이터의 마지막 거래일)")
    s.add_argument("--days", type=int, default=1, help="기준일까지 최근 N거래일을 기록 (기본 1)")
    s.add_argument("--labeler", **lab)
    s.add_argument("--fetch", action="store_true", help="네이버 금융 시세 + Google 뉴스 RSS로 최신 데이터 받기")
    s.add_argument("--query", default="SK하이닉스 주가")
    s.add_argument("--to-notion", action="store_true", help="NOTION_TOKEN·NOTION_DATABASE_ID로 날짜별 페이지 저장")
    s.add_argument("--to-file", help="Markdown 파일에도 덧붙여 저장")
    s.set_defaults(fn=cmd_daily)

    a = p.parse_args(argv)
    lazy = a.cmd == "collect" or (a.cmd == "daily" and a.fetch)   # daily --fetch는 데이터를 받은 뒤 로드
    eng = None if lazy else Engine.load(a.data_dir)
    return a.fn(a, eng) or 0


if __name__ == "__main__":
    sys.exit(main())
