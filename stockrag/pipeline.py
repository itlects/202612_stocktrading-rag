"""일별 RAG 신호 생성 → 포지션 규칙 → 백테스트 → 급등락 경고."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import build_corpus, load_cached_signals, load_news, load_prices
from .labeler import label as llm_label
from .retriever import BM25

LOOKBACK_DAYS = 3     # 장 마감 시점 기준 최근 3일(달력일) 안에 공개된 문서만 쓴다 → 미래 정보 누수 방지
HOLD_DAYS = 5         # 부정 신호가 나오면 5거래일 현금
BIG = 5.0             # |수익률| >= 5% 를 급등락으로 본다
DAILY_QUERY = "SK하이닉스 주가 실적 전망 급락 급등 원인"


@dataclass
class Engine:
    prices: pd.DataFrame
    corpus: pd.DataFrame
    bm25: BM25

    @classmethod
    def load(cls, data_dir=None) -> "Engine":
        kw = {} if data_dir is None else {"data_dir": data_dir}
        prices = load_prices(**kw)
        corpus = build_corpus(load_news(**kw))
        return cls(prices, corpus, BM25(corpus["text"].tolist()))

    # ---------- 검색 ----------
    def search(self, query: str, k: int = 3, until: pd.Timestamp | None = None, days: int | None = None):
        mask = np.ones(len(self.corpus), dtype=bool)
        if until is not None:
            d = self.corpus["date"]
            mask &= (d <= until).to_numpy()
            if days is not None:
                mask &= (d > until - pd.Timedelta(days=days)).to_numpy()
        s = self.bm25.scores(query)
        s[~mask] = -1
        idx = [i for i in np.argsort(-s)[:k] if s[i] >= 0]
        out = self.corpus.iloc[idx].copy()
        out["score"] = s[idx]
        return out

    # ---------- 신호 ----------
    def signals(self, mode: str = "rule") -> pd.DataFrame:
        if mode == "cached":
            return load_cached_signals()
        rows = []
        for t in self.prices.index:
            hits = self.search(DAILY_QUERY, k=3, until=t, days=LOOKBACK_DAYS)
            if hits.empty:
                continue
            lab, reason = llm_label(hits["text"].tolist(), mode)
            rows.append({"date": t, "retrieved": ";".join(hits["chunk_id"]), "label": lab, "reason": reason})
        return pd.DataFrame(rows, columns=["date", "retrieved", "label", "reason"])

    def positions(self, sig: pd.DataFrame) -> pd.Series:
        """부정이면 HOLD_DAYS 거래일 현금, 긍정이면 즉시 보유 복귀, 그 외 직전 상태 유지."""
        by_day = dict(zip(sig["date"], sig["label"]))
        pos, left = {}, 0
        for t in self.prices.index:
            v = by_day.get(t)
            if v == "부정":
                left = HOLD_DAYS
            elif v == "긍정":
                left = 0
            pos[t] = "현금" if left > 0 else "보유"
            left = max(0, left - 1)
        return pd.Series(pos)

    # ---------- 백테스트 ----------
    def backtest(self, sig: pd.DataFrame) -> dict:
        r = self.prices["Close"].pct_change().fillna(0)
        pos = self.positions(sig)
        hold = (pos.shift(1) == "보유").astype(float)        # 오늘 신호 → 다음 거래일 수익에 반영
        hold.iloc[0] = 1.0
        strat = r * hold

        def stats(x):
            eq = (1 + x).cumprod()
            return {"누적수익률_%": round((eq.iloc[-1] - 1) * 100, 1),
                    "최대낙폭_%": round(((eq / eq.cummax()) - 1).min() * 100, 1)}

        crash = r <= -BIG / 100
        rally = r >= BIG / 100
        return {
            "기간": f"{self.prices.index[0].date()} ~ {self.prices.index[-1].date()} ({len(r)}거래일)",
            "매수후보유": stats(r),
            "RAG신호": stats(strat),
            "현금일수": int((hold == 0).sum()),
            "폭락일(<=-5%) 회피": f"{int((crash & (hold == 0)).sum())} / {int(crash.sum())}",
            "급등일(>=+5%) 놓침": f"{int((rally & (hold == 0)).sum())} / {int(rally.sum())}",
            "equity": pd.DataFrame({"buy_hold": (1 + r).cumprod(), "rag": (1 + strat).cumprod()}),
        }

    # ---------- 경고 ----------
    def alert(self, date, sig: pd.DataFrame) -> str:
        t = pd.Timestamp(date)
        days = list(self.prices.index)
        if t not in self.prices.index:
            i = self.prices.index.searchsorted(t)
            t = days[min(i, len(days) - 1)]
        pos = self.positions(sig)
        row = sig[sig["date"] == t]
        lab = row.iloc[0]["label"] if not row.empty else None
        if lab == "부정":
            head, body = "⚠ 급락 경고", f"부정적 근거 감지 → 다음 거래일부터 {HOLD_DAYS}거래일 현금 전환(매도) 권고"
        elif pos[t] == "현금":
            head, body = "⚠ 경고 유지", "직전 부정 신호 이후 현금 유지 권고"
        elif lab == "긍정":
            head, body = "📈 상승 기대", "긍정적 근거 감지 → 보유(매수) 유지 권고"
        elif lab == "중립":
            head, body = "ℹ 보유 유지", "근거는 있으나 방향이 뚜렷하지 않음 → 보유 유지"
        else:
            head, body = "… 판단 보류", "최근 3일 안에 근거 문서 없음 → 기본 보유"
        p = self.prices.loc[t]
        lines = ["=" * 64, f"[{t.date()} 장 마감 후]  SK하이닉스 종가 {p.Close:,.0f}원 ({p.Return:+.2f}%)",
                 f"{head}: {body}"]
        if not row.empty:
            ids = self.corpus.set_index("chunk_id")
            for c in str(row.iloc[0]["retrieved"]).split(";"):
                if c in ids.index:
                    lines.append(f"   근거: {ids.loc[c, 'date'].date()} [{ids.loc[c, 'press']}] {ids.loc[c, 'title'][:45]}")
                else:
                    lines.append(f"   근거: {c} (원본 공시·리포트 청크, 샘플 데이터에는 미포함)")
            lines.append(f"   판단 이유: {str(row.iloc[0]['reason'])[:90]}")
        i = days.index(t)
        if i + 1 < len(days):
            nr = self.prices["Return"].iloc[i + 1]
            tag = ""
            if nr <= -BIG:
                tag = "→ 폭락: " + ("경고 적중 (손실 회피)" if pos[t] == "현금" else "경고 없음 (손실 노출)")
            elif nr >= BIG:
                tag = "→ 급등: " + ("기회 놓침 (현금)" if pos[t] == "현금" else "기회 포착 (보유)")
            lines.append(f"실제 다음 거래일 {days[i + 1].date()}: {nr:+.2f}% {tag}")
        lines.append("=" * 64)
        return "\n".join(lines)

    def alert_log(self, sig: pd.DataFrame, start, end) -> pd.DataFrame:
        pos = self.positions(sig)
        days = list(self.prices.index)
        by_day = dict(zip(sig["date"], sig["label"]))
        rows = []
        for i, t in enumerate(days[:-1]):
            if not (pd.Timestamp(start) <= t <= pd.Timestamp(end)):
                continue
            lab = by_day.get(t)
            if lab not in ("부정", "긍정"):
                continue
            nr = self.prices["Return"].iloc[i + 1]
            rows.append({"날짜": t.date(), "신호": lab, "권고": "현금(매도)" if pos[t] == "현금" else "보유",
                         "다음날_수익률_%": round(nr, 2)})
        return pd.DataFrame(rows)
