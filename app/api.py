"""🌐 API del CASINO GRAND RAUDER — ejecuta: uvicorn api:app --reload

Expone cada opción del juego de terminal como un endpoint, usando EXACTAMENTE la misma
lógica (game.py). Los mensajes que la terminal imprimiría se devuelven en "messages".
Documentación interactiva en /docs. Cada mano terminada se guarda en PostgreSQL (ver db.py).
"""

import io
import threading
import uuid
from contextlib import asynccontextmanager, redirect_stdout
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query

import db
import internal
import ui
from config import BET, BLACKJACK_PAYOUT
from game import Blackjack


@asynccontextmanager
async def lifespan(app):
    db.connect()
    yield
    db.close()


app = FastAPI(title="♥️♣️ CASINO GRAND RAUDER ♦️♠️", description="Blackjack como API", lifespan=lifespan)
app.include_router(internal.router)

# Una sola partida en memoria; el lock evita que dos peticiones jueguen a la vez
game = Blackjack()
game_over = False
game_id = uuid.uuid4()
round_no = 0
lock = threading.Lock()


# FUNCTION - Ejecuta una acción del juego capturando lo que imprime
def run(action, *args):
    out = io.StringIO()
    with redirect_stdout(out):
        result = action(*args)
    messages = [line.strip() for line in out.getvalue().splitlines() if line.strip()]
    return result, messages


# FUNCTION - Convierte una carta a JSON
def card_json(card):
    return {"rank": str(card.rank), "suit": card.suit, "text": str(card)}


# FUNCTION - Jugadas permitidas para la mano actual
def legal_moves():
    if not game.round_active:
        return []
    hand = game.current_hand()
    single = len(game.hands) == 1
    moves = ["hit", "stand"]
    if hand.is_fresh and game.user_money >= hand.bet:
        moves.append("double")
    if single and hand.can_split() and game.user_money >= hand.bet:
        moves.append("split")
    if hand.is_fresh and single:
        moves.append("surrender")
    return moves


# FUNCTION - Estado de la mesa (equivale a ui.show_cards)
def table(messages=()):
    house = game.house.cards
    if game.house_revealed:
        house_json = {"cards": [card_json(c) for c in house], "value": game.house.value, "hidden_cards": 0}
    else:
        house_json = {"cards": [card_json(c) for c in house[:1]], "value": house[0].value if house else 0,
                      "hidden_cards": len(house[1:])}
    return {
        "round_active": game.round_active,
        "game_over": game_over,
        "current_hand": game.current if game.round_active else None,
        "hands": [{
            "cards": [card_json(c) for c in h.cards],
            "value": h.value,
            "bet": ui.money(h.bet),
            "done": h.done,
            "result": h.result,
        } for h in game.hands],
        "house": house_json,
        "options": legal_moves(),
        "user_money": ui.money(game.user_money),
        "messages": list(messages),
    }


# FUNCTION - Filas para la BD con las manos de la ronda recién terminada
def finished_rows():
    net = {"blackjack": BLACKJACK_PAYOUT, "win": 1, "push": 0, "surrender": -0.5, "loss": -1}
    house = "  ".join(str(c) for c in game.house.cards)
    return [{
        "game_id": game_id,
        "round_no": round_no,
        "hand_no": i + 1,
        "player_cards": str(h),
        "player_value": h.value,
        "house_cards": house,
        "house_value": game.house.value,
        "bet": h.bet,
        "result": h.result,
        "net": h.bet * net[h.result],
        "user_money": game.user_money,
    } for i, h in enumerate(game.hands)]


# FUNCTION - Verificaciones de estado
def require_playing():
    if game_over:
        raise HTTPException(409, "El juego terminó. Usa PUT /game para empezar uno nuevo.")


def require_round():
    require_playing()
    if not game.round_active:
        raise HTTPException(409, "No hay una ronda en curso. Usa POST /round para repartir.")


# ============================================================================
# Endpoints
# ============================================================================
@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok"}


@app.get("/help", tags=["Sistema"], summary="ayuda: opciones disponibles")
def help_():
    return {
        "moves": {
            "POST /round/hit": "Pedir carta (hit, h)",
            "POST /round/stand": "Plantarse (stand, s)",
            "POST /round/double": "Doblar la apuesta y recibir una sola carta (double, d)",
            "POST /round/split": "Separar una pareja en dos manos (split, sp)",
            "POST /round/surrender": "Rendirse y recuperar la mitad de la apuesta (surrender, r)",
        },
        "commands": {
            "PUT /game": "Empezar un juego nuevo (reinicia dinero y estadísticas)",
            "POST /round": "Repartir una ronda nueva (continuar jugando)",
            "GET /round": "Ver las cartas de la mesa",
            "POST /game/exit": "salir: terminar el juego (si hay ronda en curso, pierdes la apuesta)",
            "GET /balance": "balance: tu dinero y el de la casa",
            "GET /summary": "resumen: apuestas hechas, ganadas y perdidas",
            "GET /deck": "mazo: cartas que aún faltan por salir",
            "GET /prob?x=X": "prob X: probabilidad de que salga una carta ≤ X (sin x: probabilidad de pasarte)",
            "GET /bd": "Historial de manos guardado en la base de datos (filtros: game_id, result, limit)",
        },
    }


@app.put("/game", tags=["Juego"], summary="Nuevo juego (reinicia todo)")
def new_game():
    global game, game_over, game_id, round_no
    with lock:
        game = Blackjack()
        game_over = False
        game_id = uuid.uuid4()
        round_no = 0
        return {"message": "🎰 ¡Bienvenido al Blackjack!", "game_id": game_id, "bet": BET, **game.balance()}


@app.post("/game/exit", tags=["Juego"], summary="salir: termina el juego")
def exit_game(tasks: BackgroundTasks):
    global game_over
    with lock:
        require_playing()
        messages = []
        if game.round_active:
            _, messages = run(game.forfeit)
            tasks.add_task(db.save_hands, finished_rows())
        game_over = True
        return {"message": "👋 ¡Gracias por jugar en el CASINO GRAND RAUDER!", "messages": messages,
                "summary": game.summary(), "balance": game.balance()}


@app.get("/round", tags=["Ronda"], summary="Ver la mesa")
def get_round():
    with lock:
        return table()


@app.post("/round", tags=["Ronda"], summary="Repartir una ronda nueva")
def new_round(tasks: BackgroundTasks):
    global round_no
    with lock:
        require_playing()
        if game.round_active:
            raise HTTPException(409, "Ya hay una ronda en curso. Termínala antes de repartir otra.")
        can_bet, messages = run(game.can_bet)
        if not can_bet:
            raise HTTPException(409, " ".join(messages))
        round_no += 1
        _, messages = run(game.start_round)
        if not game.round_active:  # Blackjack: la ronda termina al repartir
            tasks.add_task(db.save_hands, finished_rows())
        return table(messages)


def make_move(move, tasks):
    with lock:
        require_round()
        ok, messages = run(game.play_move, move)
        if not ok:
            raise HTTPException(400, " ".join(messages))

        # Avanza a la siguiente mano; si no quedan, juega la casa y liquida
        def advance():
            if not game.next_hand():
                game.finish_round()
                print("\n\nLa partida ha terminado")

        _, more = run(advance)
        if not game.round_active:
            tasks.add_task(db.save_hands, finished_rows())
        return table(messages + more)


@app.post("/round/hit", tags=["Ronda"], summary="hit (h): pedir carta")
def hit(tasks: BackgroundTasks):
    return make_move("hit", tasks)


@app.post("/round/stand", tags=["Ronda"], summary="stand (s): plantarse")
def stand(tasks: BackgroundTasks):
    return make_move("stand", tasks)


@app.post("/round/double", tags=["Ronda"], summary="double (d): doblar apuesta")
def double(tasks: BackgroundTasks):
    return make_move("double", tasks)


@app.post("/round/split", tags=["Ronda"], summary="split (sp): separar la mano")
def split(tasks: BackgroundTasks):
    return make_move("split", tasks)


@app.post("/round/surrender", tags=["Ronda"], summary="surrender (r): rendirse")
def surrender(tasks: BackgroundTasks):
    return make_move("surrender", tasks)


@app.get("/balance", tags=["Información"], summary="balance")
def balance():
    with lock:
        return game.balance()


@app.get("/summary", tags=["Información"], summary="resumen")
def summary():
    with lock:
        return game.summary()


@app.get("/deck", tags=["Información"], summary="mazo: cartas que faltan por salir")
def deck():
    with lock:
        unseen = game.unseen_cards()
        return {"total": len(unseen), "includes_house_hidden_card": not game.house_revealed and len(game.house.cards) > 1,
                "cards": ui.deck_counts(unseen)}


@app.get("/prob", tags=["Información"], summary="prob X: probabilidades de la próxima carta")
def prob(x: str | None = None):
    with lock:
        require_round()
        try:
            p = game.probabilities(game.current_hand(), x)
        except ValueError as e:
            raise HTTPException(400, str(e))
        total = p["total"]
        return {
            **p,
            "low_pct": round(p["low"] / total * 100, 1) if p["x"] is not None else None,
            "bust_pct": round(p["bust"] / total * 100, 1),
        }


@app.get("/bd", tags=["Base de datos"], summary="Historial de manos guardado en PostgreSQL")
def bd(filter_game_id: uuid.UUID | None = Query(None, alias="game_id"),
       result: Literal["win", "blackjack", "loss", "push", "surrender"] | None = None,
       limit: int = Query(20, ge=1, le=500)):
    if not db.enabled():
        raise HTTPException(503, "La base de datos no está configurada (falta DB_HOST).")
    try:
        data = db.query_hands(filter_game_id, result, limit)
        return {**db.status(), "current_game_id": game_id, **data}
    except Exception:
        db.log.exception("Fallo al consultar la base de datos")
        raise HTTPException(503, "No se pudo consultar la base de datos. Revisa los logs del servidor.")
