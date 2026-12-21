"""🧠 Estado de la partida de la API, compartido entre réplicas.

Con REDIS_HOST la partida vive en Redis, así cualquier réplica puede atender cualquier petición.
Sin REDIS_HOST queda en la memoria del proceso (solo es correcto con 1 réplica).

Variables de entorno: REDIS_HOST, REDIS_PORT (6379), REDIS_DB (0), REDIS_PASSWORD, REDIS_SSL (false).
"""

import json
import logging
import os
import threading
import uuid
from contextlib import contextmanager

import redis

from game import Blackjack

log = logging.getLogger("blackjack.state")

KEY = "blackjack:state"
LOCK_KEY = "blackjack:lock"
LOCK_TIMEOUT = 15       # Segundos máximos que se puede retener el lock (por si un pod muere con él)
LOCK_WAIT = 10          # Segundos máximos esperando a que otra petición suelte el lock


# CLASS - Partida de la API: el juego más lo que la API necesita recordar
class Session:
    def __init__(self):
        self.reset()

    # Empieza un juego nuevo
    def reset(self):
        self.game = Blackjack()
        self.game_over = False
        self.game_id = str(uuid.uuid4())
        self.round_no = 0

    # Convierte la partida a JSON
    def to_json(self):
        return json.dumps({"game": self.game.to_dict(), "game_over": self.game_over,
                           "game_id": self.game_id, "round_no": self.round_no})

    # Restaura la partida desde JSON
    @classmethod
    def from_json(cls, raw):
        data = json.loads(raw)
        session = cls.__new__(cls)
        session.game = Blackjack.from_dict(data["game"])
        session.game_over = data["game_over"]
        session.game_id = data["game_id"]
        session.round_no = data["round_no"]
        return session


# CLASS - Estado en la memoria del proceso
class MemoryStore:
    kind = "memory"

    def __init__(self):
        self._raw = None
        self._lock = threading.Lock()

    def load(self):
        return self._raw

    def save(self, raw):
        self._raw = raw

    def lock(self):
        return self._lock


# CLASS - Estado en Redis, con un lock distribuido para que dos réplicas no jueguen a la vez
class RedisStore:
    kind = "redis"

    def __init__(self, client):
        self.client = client

    def load(self):
        return self.client.get(KEY)

    def save(self, raw):
        self.client.set(KEY, raw)

    def lock(self):
        return self.client.lock(LOCK_KEY, timeout=LOCK_TIMEOUT, blocking_timeout=LOCK_WAIT)


# FUNCTION - Crea el almacén según la configuración (la conexión a Redis es perezosa)
def make_store():
    host = os.getenv("REDIS_HOST")
    if not host:
        log.warning("REDIS_HOST no está definida: el estado queda en memoria (solo válido con 1 réplica)")
        return MemoryStore()
    return RedisStore(redis.Redis(
        host=host,
        port=int(os.getenv("REDIS_PORT", "6379")),
        db=int(os.getenv("REDIS_DB", "0")),
        password=os.getenv("REDIS_PASSWORD") or None,
        ssl=os.getenv("REDIS_SSL", "false").lower() == "true",
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
        health_check_interval=30,
    ))


store = make_store()


# FUNCTION - Abre la partida: con write=True toma el lock, y al terminar sin error guarda los cambios.
# Si la petición falla (ej: HTTPException) no se guarda nada, así que un error nunca deja la partida a medias.
@contextmanager
def session(write=True):
    if not write:
        raw = store.load()
        if raw is not None:
            yield Session.from_json(raw)
            return
    with store.lock():
        raw = store.load()
        current = Session.from_json(raw) if raw is not None else Session()
        yield current
        if write or raw is None:
            store.save(current.to_json())
