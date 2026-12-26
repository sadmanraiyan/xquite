"""A small limit on login attempts, kept in memory.

Fine for one server. With several, move the counts to something shared.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import settings

_hits: dict[str, deque[float]] = defaultdict(deque)


def limit_auth(request: Request) -> None:
    now = time.monotonic()
    if len(_hits) > 10_000:  # forget addresses that went quiet
        for old in [ip for ip, hits in _hits.items() if hits[-1] < now - 60]:
            del _hits[old]
    hits = _hits[request.client.host if request.client else "unknown"]
    while hits and hits[0] < now - 60:
        hits.popleft()
    if len(hits) >= settings.auth_requests_per_minute:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Wait a minute, then try again."
        )
    hits.append(now)


def reset() -> None:
    _hits.clear()
