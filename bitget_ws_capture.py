import asyncio
import json
import time
from pathlib import Path

import websockets


WS_URL = "wss://ws.bitget.com/v2/ws/public"
OUTPUT_FILE = Path("bitget_ws_10s.jsonl")
RUN_SECONDS = 10


async def main():
    messages = []

    subscribe_msg = {
        "op": "subscribe",
        "args": [
            {
                "instType": "USDT-FUTURES",
                "channel": "trade",
                "instId": "BTCUSDT"
            }
        ]
    }

    start = time.time()

    async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=20) as ws:
        print("Verbunden")
        await ws.send(json.dumps(subscribe_msg))
        print("Subscribe gesendet")

        while time.time() - start < RUN_SECONDS:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=2)
                now = time.time()

                print(msg)

                messages.append({
                    "local_ts": now,
                    "raw": json.loads(msg)
                })
            except asyncio.TimeoutError:
                print("Keine Nachricht in den letzten 2s")

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        for item in messages:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(f"Gespeichert: {len(messages)} Nachrichten in {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())