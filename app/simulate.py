"""🤖 Simulador del CASINO GRAND RAUDER — ejecuta: python simulate.py

Juega partidas automáticas usando EXACTAMENTE la misma lógica del juego (game.py):
el simulador solo "escribe" los comandos (h, s, d, sp, r) en lugar de una persona.
"""

# ============================================================================
# ⚙️ PARÁMETROS CONFIGURABLES
# ============================================================================
HANDS_PER_SIM = 500            # Partidas (rondas) por simulación
NUM_SIMULATIONS = 100          # Cuántas veces se repite cada simulación (ver nota en el README de abajo)
SEED = 4342                    # Semilla para que los resultados sean reproducibles (None = distinto cada vez)

INITIAL_USER_MONEY = 1000
INITIAL_HOUSE_MONEY = 1_000_000
BET = 10
BLACKJACK_PAYOUT = 1.5
HOUSE_BREAKPOINT = 17

STACKS = 6                     # Barajas en el mazo
RESHUFFLE_EVERY_HAND = False   # False = el mazo se gasta entre manos (necesario para que el modo inteligente sirva)
RESHUFFLE_THRESHOLD = 0.25     # Rebaraja cuando quede menos de este % del mazo

MODES = ["azar", "basica", "inteligente"]   # Modalidades a simular

# --- Solo para el modo inteligente ---
SMART_BET_SPREAD = True       # True = también sube la apuesta cuando el mazo está a su favor
SMART_MAX_BET_MULTIPLIER = 8   # Apuesta máxima = BET x esto (si SMART_BET_SPREAD = True)
# ============================================================================

import builtins
import os
import random
import statistics
import sys
from contextlib import redirect_stdout

import game

# Sobrescribe la configuración del juego con los parámetros de arriba
game.INITIAL_USER_MONEY = INITIAL_USER_MONEY
game.INITIAL_HOUSE_MONEY = INITIAL_HOUSE_MONEY
game.BET = BET
game.BLACKJACK_PAYOUT = BLACKJACK_PAYOUT
game.HOUSE_BREAKPOINT = HOUSE_BREAKPOINT
game.STACKS = STACKS
game.RESHUFFLE_EVERY_HAND = RESHUFFLE_EVERY_HAND
game.RESHUFFLE_THRESHOLD = RESHUFFLE_THRESHOLD


# ============================================================================
# 🧮 Utilidades
# ============================================================================
def is_soft(hand):
    """True si la mano tiene un As contando como 11 (ej: A+6 = 17 'blando')."""
    hard = sum(c.low_value for c in hand.cards)
    return any(c.rank == 'A' for c in hand.cards) and hard + 10 <= 21


def legal_options(g, hand):
    fresh = hand.is_fresh
    can_double = fresh and g.user_money >= hand.bet
    can_split = len(g.hands) == 1 and hand.can_split() and g.user_money >= hand.bet
    can_surrender = fresh and len(g.hands) == 1
    return can_double, can_split, can_surrender


def true_count(unseen):
    """Qué tan favorable está el mazo, calculado con las mismas probabilidades de 'prob X'.

    P(baja) = probabilidad de que salga una carta <= 6   (prob 6, sin contar Ases)
    P(alta) = probabilidad de que salga un 10, J, Q, K o As
    Cuenta = 52 x (P(alta) - P(baja))

    Positivo -> quedan más cartas altas: favorece al jugador (más Blackjacks, la casa se pasa más).
    Negativo -> quedan más cartas bajas: favorece a la casa.
    (Es equivalente al 'true count' Hi-Lo de los contadores de cartas.)
    """
    n = len(unseen)
    if n == 0:
        return 0
    p_low = sum(1 for c in unseen if 2 <= c.low_value <= 6) / n
    p_high = sum(1 for c in unseen if c.value >= 10) / n
    return 52 * (p_high - p_low)


# ============================================================================
# 🎲 Modo 1: Puro azar
# ============================================================================
def decide_random(g, hand, up):
    can_double, can_split, can_surrender = legal_options(g, hand)
    options = ["h", "s"]
    if can_double:
        options.append("d")
    if can_split:
        options.append("sp")
    if can_surrender:
        options.append("r")
    return random.choice(options)


# ============================================================================
# 📘 Modo 2: Estrategia básica
# (varias barajas, la casa se planta en 17, doblar tras split permitido, rendición permitida)
# ============================================================================
def basic_strategy(hand, up, can_double, can_split, can_surrender):
    total = hand.value
    soft = is_soft(hand)

    # Pares
    if can_split:
        p = hand.cards[0].value
        if p in (11, 8):                                   # Siempre separar Ases y 8s
            return "sp"
        if p == 9 and up not in (7, 10, 11):
            return "sp"
        if p == 7 and up <= 7:
            return "sp"
        if p == 6 and up <= 6:
            return "sp"
        if p == 4 and up in (5, 6):
            return "sp"
        if p in (2, 3) and up <= 7:
            return "sp"
        # 5s y 10s nunca se separan: se juegan como total normal

    # Rendición
    if can_surrender and not soft:
        if total == 16 and up in (9, 10, 11):
            return "r"
        if total == 15 and up == 10:
            return "r"

    # Totales blandos (con As contando 11)
    if soft:
        if total >= 19:
            return "s"
        if total == 18:
            if 3 <= up <= 6:
                return "d" if can_double else "s"
            return "s" if up in (2, 7, 8) else "h"
        if total == 17 and 3 <= up <= 6:
            return "d" if can_double else "h"
        if total in (15, 16) and 4 <= up <= 6:
            return "d" if can_double else "h"
        if total in (13, 14) and 5 <= up <= 6:
            return "d" if can_double else "h"
        return "h"

    # Totales duros
    if total >= 17:
        return "s"
    if 13 <= total <= 16:
        return "s" if up <= 6 else "h"
    if total == 12:
        return "s" if 4 <= up <= 6 else "h"
    if total == 11:
        return "d" if can_double and up <= 10 else "h"
    if total == 10:
        return "d" if can_double and up <= 9 else "h"
    if total == 9:
        return "d" if can_double and 3 <= up <= 6 else "h"
    return "h"


def decide_basic(g, hand, up):
    return basic_strategy(hand, up, *legal_options(g, hand))


# ============================================================================
# 🧠 Modo 3: Estrategia básica + ajustes según lo que queda en el mazo
# Las desviaciones son las más rentables conocidas (las "Illustrious 18" / "Fab 4").
# ============================================================================
def decide_smart(g, hand, up):
    can_double, can_split, can_surrender = legal_options(g, hand)
    tc = true_count(g.unseen_cards())
    total = hand.value
    hard = not is_soft(hand)

    # Los pares que la básica separa (ej: 8-8) se separan siempre, antes que cualquier ajuste
    if can_split and hand.cards[0].value != 10:
        if basic_strategy(hand, up, can_double, can_split, can_surrender) == "sp":
            return "sp"

    # Rendirse más (o menos) según el mazo
    if can_surrender and hard:
        if total == 16 and up in (9, 10, 11):
            return "r"                                   # (igual que la básica)
        if total == 15 and up == 10 and tc >= 0:
            return "r"
        if total == 15 and up == 9 and tc >= 2:
            return "r"
        if total == 15 and up == 11 and tc >= 1:
            return "r"
        if total == 14 and up == 10 and tc >= 3:
            return "r"
        if total == 16 and up == 8 and tc >= 4:
            return "r"

    # Separar 10s solo si el mazo está muy cargado de cartas altas
    if can_split and hand.cards[0].value == 10:
        if (up == 5 and tc >= 5) or (up == 6 and tc >= 4):
            return "sp"

    if hard:
        # Arriesgar (pedir/doblar) o mantenerse (plantarse) según el mazo
        if total == 16 and up == 10:
            return "s" if tc >= 0 else "h"
        if total == 15 and up == 10:
            return "s" if tc >= 4 else "h"
        if total == 12 and up == 2:
            return "s" if tc >= 3 else "h"
        if total == 12 and up == 3:
            return "s" if tc >= 2 else "h"
        if total == 12 and up == 4:
            return "h" if tc < 0 else "s"
        if total == 13 and up == 2:
            return "h" if tc <= -1 else "s"
        if total == 13 and up == 3:
            return "h" if tc <= -2 else "s"
        if total == 11 and up == 11 and can_double and tc >= 1:
            return "d"
        if total == 10 and up in (10, 11) and can_double and tc >= 4:
            return "d"
        if total == 9 and up == 2 and can_double and tc >= 1:
            return "d"
        if total == 9 and up == 7 and can_double and tc >= 3:
            return "d"

    return basic_strategy(hand, up, can_double, can_split, can_surrender)


def smart_bet(g):
    """Apuesta más cuando el mazo favorece al jugador (si SMART_BET_SPREAD = True)."""
    if game.RESHUFFLE_EVERY_HAND or g.shoe.needs_shuffle(game.RESHUFFLE_THRESHOLD):
        return BET                      # Viene mazo nuevo: no hay información, apuesta mínima
    tc = true_count(g.shoe.cards)
    units = 1 if tc < 2 else min(int(tc), SMART_MAX_BET_MULTIPLIER)
    return max(BET, min(BET * units, g.user_money))


DECIDERS = {"azar": decide_random, "basica": decide_basic, "inteligente": decide_smart}
MODE_TITLES = {"azar": "🎲 PURO AZAR", "basica": "📘 ESTRATEGIA BÁSICA",
               "inteligente": "🧠 BÁSICA + PROBABILIDADES DEL MAZO"}


# ============================================================================
# 🎰 Motor de simulación
# ============================================================================
def run_session(mode, seed):
    """Juega una sesión (hasta HANDS_PER_SIM rondas o bancarrota) y devuelve sus métricas."""
    if seed is not None:
        random.seed(seed)
    game.BET = BET
    g = game.Blackjack()
    decide = DECIDERS[mode]
    state = {"rounds": 1, "wagered": 0, "doubles": 0, "splits": 0}

    def fake_input(prompt=""):
        if "Enter" in prompt:
            return ""
        if "continuar" in prompt:
            if state["rounds"] >= HANDS_PER_SIM:
                return "n"
            state["rounds"] += 1
            if mode == "inteligente" and SMART_BET_SPREAD:
                game.BET = smart_bet(g)
            return "s"
        hand = g.hands[g.current]
        move = decide(g, hand, g.house.cards[0].value)
        if move == "d":
            state["doubles"] += 1
        elif move == "sp":
            state["splits"] += 1
        return move

    original_resolve = g._resolve

    def tracked_resolve(hand, result):
        state["wagered"] += hand.bet
        original_resolve(hand, result)

    g._resolve = tracked_resolve

    original_input = builtins.input
    builtins.input = fake_input
    try:
        with open(os.devnull, "w") as devnull, redirect_stdout(devnull):
            g.play()
    finally:
        builtins.input = original_input
        game.BET = BET

    return {
        "rounds": state["rounds"],
        "hands": g.total_hands,
        "wins": g.total_wins,
        "losses": g.total_losses,
        "pushes": g.total_pushes,
        "surrenders": g.total_surrenders,
        "blackjacks": g.total_blackjacks,
        "doubles": state["doubles"],
        "splits": state["splits"],
        "wagered": state["wagered"],
        "profit": g.user_money - INITIAL_USER_MONEY,
        "user_broke": g.user_money < game.BET,
        "house_broke": g.house_money < BET,
    }


def run_mode(mode):
    sessions = []
    for i in range(NUM_SIMULATIONS):
        seed = None if SEED is None else SEED + i     # Misma semilla por sesión en todas las modalidades
        sessions.append(run_session(mode, seed))
        done = (i + 1) * 30 // NUM_SIMULATIONS
        print(f"\r   {MODE_TITLES[mode]:<40} [{'█' * done}{'░' * (30 - done)}] {i + 1}/{NUM_SIMULATIONS}",
              end="", flush=True)
    print()
    return sessions


# ============================================================================
# 📊 Métricas
# ============================================================================
def money(x):
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x):,.2f}"


def summarize(sessions):
    total = lambda k: sum(s[k] for s in sessions)
    profits = [s["profit"] for s in sessions]
    hands = total("hands")
    wagered = total("wagered")
    return {
        "rondas": total("rounds"),
        "manos": hands,
        "win%": total("wins") / hands * 100,
        "loss%": total("losses") / hands * 100,
        "push%": total("pushes") / hands * 100,
        "surr%": total("surrenders") / hands * 100,
        "blackjacks": total("blackjacks"),
        "doubles": total("doubles"),
        "splits": total("splits"),
        "apostado": wagered,
        "neto": sum(profits),
        "ganancia": sum(p for p in profits if p > 0),
        "perdida": -sum(p for p in profits if p < 0),
        "promedio": statistics.mean(profits),
        "mediana": statistics.median(profits),
        "mejor": max(profits),
        "peor": min(profits),
        "sesiones+": sum(1 for p in profits if p > 0) / len(profits) * 100,
        "quiebras": sum(s["user_broke"] for s in sessions),
        "quiebras_casa": sum(s["house_broke"] for s in sessions),
        "ventaja": -sum(profits) / wagered * 100 if wagered else 0,
    }


def print_mode(mode, m):
    print("\n" + "=" * 60)
    print(f"{MODE_TITLES[mode]}")
    print("=" * 60)
    print(f"🎴 Rondas jugadas: {m['rondas']:,}   🃏 Manos (incluye splits): {m['manos']:,}")
    print(f"✅ Victorias: {m['win%']:.1f}%   ❌ Derrotas: {m['loss%']:.1f}%   "
          f"🟰 Empates: {m['push%']:.1f}%   🏳️ Rendiciones: {m['surr%']:.1f}%")
    print(f"🎩 Blackjacks: {m['blackjacks']:,}   💰 Dobles: {m['doubles']:,}   ✂️ Splits: {m['splits']:,}")
    print(f"🪙 Total apostado: {money(m['apostado'])}")
    print(f"📈 Ganancia (sesiones ganadoras): {money(m['ganancia'])}")
    print(f"📉 Pérdida (sesiones perdedoras): {money(m['perdida'])}")
    print(f"💵 Beneficio neto total: {money(m['neto'])}")
    print(f"💵 Beneficio promedio por sesión: {money(m['promedio'])}   (mediana {money(m['mediana'])})")
    print(f"🏆 Mejor sesión: {money(m['mejor'])}   💀 Peor sesión: {money(m['peor'])}")
    print(f"🍀 Sesiones que terminaron ganando: {m['sesiones+']:.1f}%")
    print(f"🪦 Sesiones en bancarrota: {m['quiebras']}   😱 Casa en bancarrota: {m['quiebras_casa']}")
    print(f"🏦 Ventaja de la casa: {m['ventaja']:+.2f}% de lo apostado "
          f"({'pierdes' if m['ventaja'] > 0 else 'ganas'} {money(abs(m['ventaja']) / 100 * BET)} por cada {money(BET)})")


def print_comparison(results):
    print("\n" + "=" * 60)
    print("🏁 COMPARACIÓN FINAL")
    print("=" * 60)
    names = {"azar": "🎲 Azar", "basica": "📘 Básica", "inteligente": "🧠 Inteligente"}
    print(f"{'':<16}{'Neto total':>16}{'Prom/sesión':>14}{'Ventaja casa':>14}")
    ranking = sorted(results.items(), key=lambda kv: kv[1]["neto"], reverse=True)
    medals = ["🥇", "🥈", "🥉"]
    for i, (mode, m) in enumerate(ranking):
        medal = medals[i] if i < 3 else "  "
        print(f"{medal} {names[mode]:<13}{money(m['neto']):>16}{money(m['promedio']):>14}{m['ventaja']:>+13.2f}%")


def main():
    print("=" * 60)
    print("🤖 SIMULADOR — ♥️♣️ CASINO GRAND RAUDER ♦️♠️")
    print("=" * 60)
    print(f"🎴 {NUM_SIMULATIONS} sesiones x {HANDS_PER_SIM} partidas por modalidad")
    print(f"💵 Jugador: {money(INITIAL_USER_MONEY)}   🏦 Casa: {money(INITIAL_HOUSE_MONEY)}   🪙 Apuesta: {money(BET)}")
    print(f"🃏 {STACKS} baraja(s)   🔀 Rebarajar cada mano: {'Sí' if RESHUFFLE_EVERY_HAND else 'No'}"
          f"   📈 Apuesta variable (modo inteligente): {'Sí' if SMART_BET_SPREAD else 'No'}\n")

    results = {}
    for mode in MODES:
        results[mode] = summarize(run_mode(mode))
    for mode in MODES:
        print_mode(mode, results[mode])
    print_comparison(results)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Simulación cancelada.")
        sys.exit(1)