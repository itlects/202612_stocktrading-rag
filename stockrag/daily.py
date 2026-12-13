"""매 거래일 장 마감 후 '이상 탐지' 기록 만들기 + (선택) 최신 시세 받아오기.

- fetch_prices : 네이버 금융 일봉 차트(XML, 키 불필요)로 최근 시세를 받아 prices.csv 뒤에 붙인다
- daily_record : 종가·등락률·거래량 배수·RAG 신호·권고·근거 문서를 한 줄(dict)로 정리
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .pipeline import BIG, HOLD_DAYS, Engine

NAVER = "https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count={n}&requestType=0"
VOL_WINDOW = 20      # 거래량 이상: 직전 20거래일 평균의
VOL_MULT = 2.0       # 2배 이상
WEEKDAY = "월화수목금토일"


def parse_naver_chart(xml_text: str) -> pd.DataFrame:
    """<item data="20261211|시가|고가|저가|종가|거래량" /> 형식을 OHLCV 표로 바꾼다."""
    rows = []
    for d in re.findall(r'<item data="([^"]+)"', xml_text):
        day, o, h, l, c, v = d.split("|")[:6]
        rows.append({"Date": pd.Timestamp(day), "Open": int(o), "High": int(h), "Low": int(l),
                     "Close": int(c), "Volume": int(v)})
    return pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"])


def fetch_prices(data_dir: Path, code: str = "000660", n: int = 60) -> int:
    """최근 n거래일 시세를 받아 prices.csv 에 합친다. 새로 추가된 행 수를 돌려준다."""
    import requests

    res = requests.get(NAVER.format(code=code, n=n), timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    res.raise_for_status()
    new = parse_naver_chart(res.content.decode("euc-kr", errors="replace"))
    path = Path(data_dir) / "prices.csv"
    old = pd.read_csv(path, parse_dates=["Date"])
    before = len(old)
    df = pd.concat([old, new]).drop_duplicates("Date", keep="last").sort_values("Date")
    df.to_csv(path, index=False, date_format="%Y-%m-%d")
    return len(df) - before


def daily_record(eng: Engine, date, sig: pd.DataFrame) -> dict:
    """한 거래일의 이상 탐지 결과. date가 휴장일이면 그 이전 마지막 거래일을 쓴다."""
    px = eng.prices
    t = pd.Timestamp(date)
    if t not in px.index:
        t = px.index[px.index <= t][-1]
    i = px.index.get_loc(t)
    p = px.loc[t]
    prev_vol = px["Volume"].iloc[max(0, i - VOL_WINDOW):i]
    vol_ratio = float(p.Volume / prev_vol.mean()) if len(prev_vol) else 1.0

    if p.Return >= BIG:
        anomaly = "급등"
    elif p.Return <= -BIG:
        anomaly = "급락"
    elif vol_ratio >= VOL_MULT:
        anomaly = "거래량 급증"
    else:
        anomaly = "정상"

    pos = eng.positions(sig)
    row = sig[sig["date"] == t]
    lab = row.iloc[0]["label"] if not row.empty else None
    if lab == "부정":
        rec, msg = "현금 전환", f"⚠ 급락 경고: 부정적 근거 감지 → 다음 거래일부터 {HOLD_DAYS}거래일 현금 전환 권고"
    elif pos[t] == "현금":
        rec, msg = "현금 유지", "⚠ 경고 유지: 직전 부정 신호 이후 현금 유지 권고"
    elif lab == "긍정":
        rec, msg = "보유", "📈 상승 기대: 긍정적 근거 감지 → 보유 유지 권고"
    elif lab == "중립":
        rec, msg = "보유", "ℹ 보유 유지: 근거는 있으나 방향이 뚜렷하지 않음"
    else:
        rec, msg = "보유", "… 판단 보류: 최근 3일 안에 근거 문서 없음 → 기본 보유"
    if anomaly != "정상":
        msg = f"[이상: {anomaly}] " + msg

    docs, reason = [], ""
    if not row.empty:
        ids = eng.corpus.set_index("chunk_id")
        for c in str(row.iloc[0]["retrieved"]).split(";"):
            if c in ids.index:
                docs.append(f"{ids.loc[c, 'date'].date()} [{ids.loc[c, 'press']}] {ids.loc[c, 'title']}")
            else:
                docs.append(f"{c} (원본 공시·리포트 청크)")
        reason = str(row.iloc[0]["reason"])
    nxt = float(px["Return"].iloc[i + 1]) if i + 1 < len(px) else None
    return {
        "title": f"{t.date()} ({WEEKDAY[t.weekday()]})",
        "date": str(t.date()),
        "close": float(p.Close),
        "return_pct": round(float(p.Return), 2),
        "volume": int(p.Volume),
        "vol_ratio": round(vol_ratio, 2),
        "anomaly": anomaly,
        "signal": lab if lab in ("긍정", "중립", "부정") else "근거 없음",
        "recommendation": rec,
        "message": msg,
        "docs": docs,
        "reason": reason,
        "next_return_pct": None if nxt is None else round(nxt, 2),
        "alert_text": eng.alert(t, sig),
    }


def last_trading_days(eng: Engine, date=None, n: int = 1) -> list[pd.Timestamp]:
    t = pd.Timestamp(date) if date else eng.prices.index[-1]
    days = eng.prices.index[eng.prices.index <= t]
    return list(days[-n:])
