"""Rate limiting simples para rotas sensíveis a força bruta (login, esqueci-senha).

shortcut: em memória por processo — não funciona corretamente com múltiplos
workers/instâncias (cada um teria sua própria contagem). Se escalar
horizontalmente, trocar por um contador no Redis.
"""
import threading
import time
from typing import Dict, List

from fastapi import HTTPException, status

_lock = threading.Lock()
_tentativas: Dict[str, List[float]] = {}


def checar_limite(chave: str, max_tentativas: int, janela_segundos: int) -> None:
    """Levanta HTTP 429 se `chave` já tentou `max_tentativas` vezes na janela."""
    agora = time.monotonic()
    with _lock:
        tentativas = [t for t in _tentativas.get(chave, []) if agora - t < janela_segundos]
        if len(tentativas) >= max_tentativas:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas. Aguarde alguns minutos antes de tentar novamente.",
            )
        tentativas.append(agora)
        _tentativas[chave] = tentativas
