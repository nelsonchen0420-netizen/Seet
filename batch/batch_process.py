"""批次處理腳本：把 inputs.txt 每一行交給 Claude 處理，結果寫進 results.jsonl。

用法：
  export ANTHROPIC_API_KEY="你的key"
  python batch_process.py submit    # 送出批次，會印出 batch id 並存到 .batch_id
  python batch_process.py status    # 查進度
  python batch_process.py fetch     # 完成後下載結果到 results.jsonl
"""
import json
import sys
from pathlib import Path

import anthropic

MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
# 要 Claude 對每一行做什麼，改這裡
INSTRUCTION = "請用繁體中文，把以下內容摘要成三個重點條列："

HERE = Path(__file__).parent
INPUT = HERE / "inputs.txt"
OUTPUT = HERE / "results.jsonl"
ID_FILE = HERE / ".batch_id"

client = anthropic.Anthropic()  # 讀取 ANTHROPIC_API_KEY


def submit():
    lines = [l.strip() for l in INPUT.read_text(encoding="utf-8").splitlines() if l.strip()]
    requests = [
        {
            "custom_id": f"item-{i}",
            "params": {
                "model": MODEL,
                "max_tokens": MAX_TOKENS,
                "messages": [{"role": "user", "content": f"{INSTRUCTION}\n\n{text}"}],
            },
        }
        for i, text in enumerate(lines)
    ]
    batch = client.messages.batches.create(requests=requests)
    ID_FILE.write_text(batch.id)
    print(f"已送出 {len(requests)} 筆，batch id: {batch.id}")


def status():
    batch = client.messages.batches.retrieve(ID_FILE.read_text().strip())
    print("狀態:", batch.processing_status, batch.request_counts)


def fetch():
    batch_id = ID_FILE.read_text().strip()
    batch = client.messages.batches.retrieve(batch_id)
    if batch.processing_status != "ended":
        print("尚未完成:", batch.processing_status)
        return
    lines = [l.strip() for l in INPUT.read_text(encoding="utf-8").splitlines() if l.strip()]
    with OUTPUT.open("w", encoding="utf-8") as f:
        for r in client.messages.batches.results(batch_id):
            idx = int(r.custom_id.split("-")[1])
            if r.result.type == "succeeded":
                out = r.result.message.content[0].text
            else:
                out = f"[失敗: {r.result.type}]"
            f.write(json.dumps({"input": lines[idx], "output": out}, ensure_ascii=False) + "\n")
    print(f"結果已寫入 {OUTPUT}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"submit": submit, "status": status, "fetch": fetch}.get(cmd, lambda: print(__doc__))()
