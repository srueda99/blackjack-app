"""🗄️ Persistencia en PostgreSQL (RDS) del historial de manos jugadas por la API.

La conexión se configura con variables de entorno:
DB_HOST, DB_PORT (5432), DB_NAME (blackjack), DB_USER, DB_PASSWORD, DB_SSLMODE (require).
Si DB_HOST no está definida, la base de datos queda desactivada y el juego funciona igual.
"""

import logging
import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

log = logging.getLogger("blackjack.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS hands (
    id            BIGSERIAL PRIMARY KEY,
    game_id       UUID          NOT NULL,
    round_no      INTEGER       NOT NULL,
    hand_no       INTEGER       NOT NULL,
    player_cards  TEXT          NOT NULL,
    player_value  INTEGER       NOT NULL,
    house_cards   TEXT          NOT NULL,
    house_value   INTEGER       NOT NULL,
    bet           NUMERIC(12,2) NOT NULL,
    result        TEXT          NOT NULL,
    net           NUMERIC(12,2) NOT NULL,
    user_money    NUMERIC(12,2) NOT NULL,
    played_at     TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS hands_game_id_idx ON hands (game_id);
CREATE INDEX IF NOT EXISTS hands_played_at_idx ON hands (played_at DESC);
"""

INSERT = """
INSERT INTO hands (game_id, round_no, hand_no, player_cards, player_value, house_cards,
                   house_value, bet, result, net, user_money)
VALUES (%(game_id)s, %(round_no)s, %(hand_no)s, %(player_cards)s, %(player_value)s, %(house_cards)s,
        %(house_value)s, %(bet)s, %(result)s, %(net)s, %(user_money)s)
"""

pool = None
schema_ready = False


# FUNCTION - Indica si la base de datos está configurada
def enabled():
    return pool is not None


# FUNCTION - Crea el pool de conexiones (no falla si la BD aún no responde)
def connect():
    global pool
    if not os.getenv("DB_HOST"):
        log.warning("DB_HOST no está definida: la base de datos queda desactivada")
        return
    pool = ConnectionPool(
        kwargs={
            "host": os.environ["DB_HOST"],
            "port": int(os.getenv("DB_PORT", "5432")),
            "dbname": os.getenv("DB_NAME", "blackjack"),
            "user": os.getenv("DB_USER"),
            "password": os.getenv("DB_PASSWORD"),
            "sslmode": os.getenv("DB_SSLMODE", "require"),
            "connect_timeout": 5,
            "application_name": "blackjack-api",
        },
        min_size=1,
        max_size=int(os.getenv("DB_POOL_SIZE", "5")),
        timeout=5,
        open=False,
    )
    pool.open(wait=False)
    try:
        ensure_schema()
    except Exception as e:
        log.error("No se pudo preparar la base de datos (se reintentará): %s", e)


# FUNCTION - Cierra el pool de conexiones
def close():
    if pool is not None:
        pool.close()


# FUNCTION - Crea la tabla si no existe (solo una vez)
def ensure_schema():
    global schema_ready
    if schema_ready:
        return
    with pool.connection() as conn:
        conn.execute(SCHEMA)
    schema_ready = True


# FUNCTION - Guarda las manos de una ronda terminada
def save_hands(rows):
    if not enabled() or not rows:
        return
    try:
        ensure_schema()
        with pool.connection() as conn, conn.cursor() as cur:
            cur.executemany(INSERT, rows)
    except Exception as e:
        log.error("No se pudieron guardar %d manos en la base de datos: %s", len(rows), e)


# FUNCTION - Estado de la conexión
def status():
    with pool.connection() as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
    return {"connected": True, "server_version": version}


# FUNCTION - Consulta el historial de manos con filtros opcionales
def query_hands(game_id=None, result=None, limit=20):
    ensure_schema()
    where, params = [], {"limit": limit}
    if game_id:
        where.append("game_id = %(game_id)s")
        params["game_id"] = game_id
    if result:
        where.append("result = %(result)s")
        params["result"] = result
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""
            SELECT count(*) AS hands,
                   count(DISTINCT game_id) AS games,
                   coalesce(sum(bet), 0) AS total_bet,
                   coalesce(sum(net), 0) AS net_profit,
                   count(*) FILTER (WHERE result IN ('win', 'blackjack')) AS wins,
                   count(*) FILTER (WHERE result = 'blackjack') AS blackjacks,
                   count(*) FILTER (WHERE result = 'loss') AS losses,
                   count(*) FILTER (WHERE result = 'push') AS pushes,
                   count(*) FILTER (WHERE result = 'surrender') AS surrenders
            FROM hands {where_sql}
        """, params)
        stats = cur.fetchone()
        cur.execute(f"""
            SELECT id, game_id, round_no, hand_no, player_cards, player_value, house_cards,
                   house_value, bet, result, net, user_money, played_at
            FROM hands {where_sql}
            ORDER BY id DESC
            LIMIT %(limit)s
        """, params)
        hands = cur.fetchall()
    return {"stats": stats, "hands": hands}
