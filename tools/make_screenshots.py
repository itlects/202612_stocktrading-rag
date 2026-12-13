"""CLI 실제 실행 결과를 터미널 스타일 PNG로 저장한다 (발표자료·README용).

사용: python tools/make_screenshots.py  → docs/screenshots/*.png
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
MAIN = "/usr/share/fonts/truetype/nanum/NanumGothicCoding.ttf"
FALLBACK = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"]
SIZE = 17

CMDS = {
    "01_search": ["search", "1분기 영업이익은 얼마였고 시장 예상보다 높았어?"],
    "02_alert": ["alert", "2026-07-15", "2026-10-29", "--labeler", "cached"],
    "03_alerts": ["alerts", "2026-07-01", "2026-08-31"],
    "04_backtest": ["backtest", "--plot"],
    "05_tests": None,
}


def fonts():
    main = ImageFont.truetype(MAIN, SIZE)
    cmap = TTFont(MAIN).getBestCmap()
    fb = []
    for p in FALLBACK:
        if Path(p).exists():
            try:
                fb.append((ImageFont.truetype(p, SIZE), TTFont(p).getBestCmap()))
            except OSError:
                pass
    return main, cmap, fb


def render(prompt: str, text: str, path: Path):
    main, cmap, fb = fonts()
    lines = [f"$ {prompt}"] + text.rstrip().splitlines()
    cw, lh = SIZE * 0.55, int(SIZE * 1.45)
    width = int(max(sum(2 if ord(ch) > 0x2E80 else 1 for ch in l) for l in lines) * cw + 60)
    img = Image.new("RGB", (max(width, 700), lh * len(lines) + 70), "#1e1e1e")
    d = ImageDraw.Draw(img)
    for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        d.ellipse((15 + i * 22, 12, 29 + i * 22, 26), fill=c)
    y = 45
    for n, line in enumerate(lines):
        x = 20
        color = "#7ee787" if n == 0 else "#ffa657" if ("⚠" in line or "경고" in line[:12]) else "#e6edf3"
        for ch in line:
            f = main
            if ord(ch) not in cmap or ch in "→⚠📈ℹ…":
                f = next((ff for ff, cm in fb if ord(ch) in cm), main)
            d.text((x, y), ch, font=f, fill=color)
            x += d.textlength(ch, font=f)
        y += lh
    img.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, args in CMDS.items():
        if args is None:
            cmd, prompt = [sys.executable, "-m", "pytest", "-q"], "pytest -q"
        else:
            cmd = [sys.executable, "-m", "stockrag", *args]
            prompt = "python -m stockrag " + " ".join(f'"{a}"' if " " in a else a for a in args)
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        render(prompt, res.stdout + res.stderr, OUT / f"{name}.png")
        print("saved", name)
    (ROOT / "outputs" / "backtest.png").replace(OUT / "backtest.png")


if __name__ == "__main__":
    main()
