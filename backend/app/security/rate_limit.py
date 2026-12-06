"""Rate limiter en memoria por IP/ruta para proteger endpoints de autenticación."""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from app.core.exceptions import RateLimitError

_LOCK = Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def check_ip_rate_limit(
    request: Request,
    *,
    scope: str,
    max_requests: int = 20,
    window_seconds: int = 60,
) -> str | None:
    """Valida cuota por IP en ventana deslizante y devuelve la IP del cliente si existe."""
    client_ip = request.client.host if request.client else None
    key = f"{scope}:{client_ip or 'unknown'}"
    now = time.monotonic()
    cutoff = now - window_seconds

    with _LOCK:
        bucket = _BUCKETS[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise RateLimitError("Demasiadas solicitudes desde esta dirección IP.")
        bucket.append(now)

    return client_ip


def reset_rate_limits() -> None:
    """Limpia contadores en memoria (útil para suites de pruebas)."""
    with _LOCK:
        _BUCKETS.clear()
