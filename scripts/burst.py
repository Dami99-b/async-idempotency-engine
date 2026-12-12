"""Send many identical payment requests at the same moment and check that the
payment runs exactly once.

Every request carries the same idempotency key and body. The engine must run
one of them (200), answer the rest with 409 or a cached replay, replay the
stored response on a later retry, and reject a changed body under the same
key with 400.

    python scripts/burst.py --base http://localhost:8080 --n 1000
    python scripts/burst.py --base http://localhost:8001 --base http://localhost:8002 --n 1000

Repeat --base to spread the burst over several API instances. Exits with
status 1 unless the payment ran exactly once.
"""

import argparse
import asyncio
import sys
import uuid
from collections import Counter

import httpx

REPLAY_HEADER = "Idempotent-Replay"


async def run(bases: list[str], n: int) -> bool:
    key = str(uuid.uuid4())
    body = {"user_id": "u_burst", "amount": 5000.0, "currency": "NGN"}
    headers = {"X-Idempotency-Key": key}
    urls = [f"{bases[i % len(bases)]}/api/v1/payments" for i in range(n)]

    limits = httpx.Limits(max_connections=n, max_keepalive_connections=n)
    async with httpx.AsyncClient(timeout=30, limits=limits) as client:
        burst = await asyncio.gather(
            *(client.post(url, json=body, headers=headers) for url in urls), return_exceptions=True
        )

        outcomes: Counter = Counter()
        executed = []
        for response in burst:
            if isinstance(response, Exception):
                outcomes[type(response).__name__] += 1
            elif response.status_code == 200 and response.headers.get(REPLAY_HEADER) != "true":
                outcomes["executed"] += 1
                executed.append(response.json())
            elif response.status_code == 200:
                outcomes["replayed"] += 1
            else:
                outcomes[str(response.status_code)] += 1

        # Wait for the one execution to finish, then retry once more.
        await asyncio.sleep(1.0)
        retry = await client.post(urls[0], json=body, headers=headers)
        replay_ok = (
            retry.status_code == 200
            and retry.headers.get(REPLAY_HEADER) == "true"
            and len(executed) == 1
            and retry.json().get("transaction_id") == executed[0].get("transaction_id")
        )

        changed = await client.post(urls[-1], json={**body, "amount": 5001.0}, headers=headers)

    print(f"{n} concurrent duplicates over {len(bases)} base URL(s): {dict(outcomes)}")
    print(f"retry after completion replayed the same transaction: {replay_ok}")
    print(f"changed payload under the same key: HTTP {changed.status_code}")

    ok = outcomes["executed"] == 1 and replay_ok and changed.status_code == 400
    print(f"payment ran {outcomes['executed']} time(s): {'PASS' if ok else 'FAIL'}")
    return ok


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", action="append", help="API base URL (repeatable)")
    parser.add_argument("--n", type=int, default=1000, help="number of concurrent duplicates")
    args = parser.parse_args()
    bases = args.base or ["http://localhost:8000"]
    sys.exit(0 if asyncio.run(run(bases, args.n)) else 1)


if __name__ == "__main__":
    main()
