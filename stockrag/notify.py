"""경고 메시지 전달: 콘솔(기본), Markdown 파일, Slack Incoming Webhook(환경변수)."""
from __future__ import annotations

import os
from pathlib import Path


def send(text: str, to_file: str | None = None) -> list[str]:
    done = ["console"]
    print(text)
    if to_file:
        p = Path(to_file)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write("```\n" + text + "\n```\n\n")
        done.append(f"file:{p}")
    hook = os.environ.get("SLACK_WEBHOOK_URL")   # 키·URL은 코드에 적지 않고 환경변수로만 받는다
    if hook:
        import requests
        requests.post(hook, json={"text": f"```{text}```"}, timeout=10).raise_for_status()
        done.append("slack")
    return done
