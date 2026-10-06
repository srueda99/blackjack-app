from collections import Counter
from cards import RANKS, SUITS, SUIT_ICONS

SUIT_NAMES = {'hearts': 'Corazones', 'diamonds': 'Diamantes', 'clubs': 'Tréboles', 'spades': 'Picas'}

# FUNCTION - Parsea a entero
def money(x):
    x = round(x, 2)
    return int(x) if x == int(x) else x

# FUNCTION - Muestra el banner
def banner(game):
    print("=" * 50)
    print("♥️♣️ CASINO GRAND RAUDER ♦️♠️ ")
    print("🎰 ¡Bienvenido al Blackjack!")
    print("💵 Dinero del jugador: $", money(game.user_money))
    print("💵 Dinero de la casa: $", money(game.house_money))
    print("=" * 50)

# FUNCTION - Muestra las instrucciones
def instructions():
    print("\n📜 Recuerda que debes responder con una de las siguientes opciones: hit (h), stand (s), double (d), split (sp), surrender (r)")
    print("También puedes escribir:")
    print("- salir: para terminar el juego.")
    print("- balance: para ver tu dinero y el de la casa.")
    print("- resumen: para ver cuantas apuestas has hecho y ganado o perdido.")
    print("- mazo: para ver las cartas que aún faltan por salir.")
    print("- prob X: probabilidad de que te salga una carta menor o igual a X.")
    print("- prob: probabilidad de pasarte de 21 si pides carta.")
    print("- ayuda: para ver de nuevo estas opciones.")
    print("\n\n  ♥️♣️♦️♠️  \n\n")

# FUNCTION - Muestra las cartas
def show_cards(game):
    print()
    split = len(game.hands) > 1
    for i, hand in enumerate(game.hands):
        label = f"🃏 TÚ (mano {i + 1}): " if split else "🃏 TÚ: "
        pointer = "  👈" if split and i == game.current and not game.house_revealed else ""
        print(f"{label}{hand}   ➡️  {hand.value}{pointer}")
    if game.house_revealed:
        print(f"🃏 CASA: {game.house}   ➡️  {game.house.value}")
    else:
        print(f"🃏 CASA: {game.house.cards[0]}  🂠")

# FUNCTION - Muestra el balance
def print_balance(game):
    b = game.balance()
    print("💵 Dinero del jugador: $", b["user_money"])
    if b["bet_in_play"]:
        print("💰 Apuesta en juego: $", b["bet_in_play"])
    print("💵 Dinero de la casa: $", b["house_money"])
    print("💵 Ganancia total: $", b["total_gain"])
    print("💵 Pérdida total: $", b["total_loss"])
    print("💵 Beneficio neto: $", b["net_profit"])
    if b["profit_per_bet"] is not None:
        print("💵 Beneficio por apuesta: $", b["profit_per_bet"])

# FUNCTION - Muestra el resumen de apuestas
def print_resumen(game):
    print("📊 Resumen:")
    r = game.summary()
    if r["hands"] == 0:
        print("📊 Aún no has terminado ninguna mano.")
        return
    print("📊 Apuestas realizadas: ", r["hands"])
    print("📊 Victorias: ", r["wins"], f"(🎩 {r['blackjacks']} con Blackjack)")
    print("📊 Derrotas: ", r["losses"])
    print("📊 Empates: ", r["pushes"])
    print("📊 Rendiciones: ", r["surrenders"])
    print(f"📊 Porcentaje de victorias: {r['win_pct']:.1f}%")
    print(f"📊 Porcentaje de derrotas: {r['loss_pct']:.1f}%")
    print(f"📊 Porcentaje de empates: {r['push_pct']:.1f}%")

# FUNCTION - Muestra las cartas que quedan por salir
def deck(unseen):
    print(f"🃏 Cartas que aún faltan por salir ({len(unseen)}, incluye la carta oculta de la casa):")
    for suit, counts in deck_counts(unseen).items():
        ranks = [f"{r}×{n}" if n > 1 else str(r) for r, n in counts.items()]
        print(f"{SUIT_ICONS[suit]} {SUIT_NAMES[suit]}: ", "  ".join(ranks) or "—")

# FUNCTION - Cuenta las cartas que quedan por palo y valor
def deck_counts(unseen):
    result = {}
    for suit in SUITS:
        counts = Counter(c.rank for c in unseen if c.suit == suit)
        result[suit] = {str(r): counts[r] for r in RANKS if counts[r]}
    return result

# FUNCTION - Calcula la probabilidad de que salga una carta menor o igual a X
def print_prob(total, x=None, low=0, bust=0):
    print("🎲 Cartas sin ver: ", total)
    if x is not None:
        print(f"🎯 Probabilidad de que salga una carta ≤ {x}: {low / total * 100:.1f}% ({low}/{total})")
    print(f"💥 Probabilidad de pasarte si pides carta: {bust / total * 100:.1f}% ({bust}/{total})")

# FUNCTION - Pregunta si el usuario desea continuar jugando
def ask_continue():
    choice = input("¿Deseas continuar jugando? (s/n): ").strip().lower()
    while choice != "s" and choice != "n":
        print("⚠️ ¡Opción inválida!")
        choice = input("¿Deseas continuar jugando? (s/n): ").strip().lower()
    return choice == "s"

# FUNCTION - Mensaje de despedida
def goodbye(game):
    print("\n" + "=" * 50)
    print("👋 ¡Gracias por jugar en el CASINO GRAND RAUDER!")
    print_resumen(game)
    print_balance(game)
    print("=" * 50)