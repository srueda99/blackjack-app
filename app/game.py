import ui
from cards import Hand, Shoe, hand_value
from config import (BET, BLACKJACK_PAYOUT, HOUSE_BREAKPOINT, INITIAL_HOUSE_MONEY,
                    INITIAL_USER_MONEY, RESHUFFLE_EVERY_HAND, RESHUFFLE_THRESHOLD, STACKS)

LETTER_VALUES = {'a': 1, 'j': 10, 'q': 10, 'k': 10}
MOVES = {'hit': 'hit', 'h': 'hit', 'stand': 'stand', 's': 'stand', 'double': 'double', 'd': 'double',
         'split': 'split', 'sp': 'split', 'surrender': 'surrender', 'r': 'surrender'}


class Blackjack:
    def __init__(self):
        self.user_money = INITIAL_USER_MONEY
        self.house_money = INITIAL_HOUSE_MONEY
        self.total_hands = 0
        self.total_wins = 0
        self.total_losses = 0
        self.total_pushes = 0
        self.total_surrenders = 0
        self.total_blackjacks = 0
        self.shoe = Shoe(STACKS)
        self.hands = []
        self.house = Hand()
        self.current = 0
        self.house_revealed = False
        self.round_active = False

    # FUNCTION - Convierte la partida completa a un dict JSON (para guardarla fuera de memoria)
    def to_dict(self):
        return {
            "user_money": self.user_money,
            "house_money": self.house_money,
            "total_hands": self.total_hands,
            "total_wins": self.total_wins,
            "total_losses": self.total_losses,
            "total_pushes": self.total_pushes,
            "total_surrenders": self.total_surrenders,
            "total_blackjacks": self.total_blackjacks,
            "shoe": self.shoe.to_dict(),
            "hands": [h.to_dict() for h in self.hands],
            "house": self.house.to_dict(),
            "current": self.current,
            "house_revealed": self.house_revealed,
            "round_active": self.round_active,
        }

    # FUNCTION - Restaura una partida desde un dict JSON
    @classmethod
    def from_dict(cls, data):
        game = cls.__new__(cls)
        for key in ("user_money", "house_money", "total_hands", "total_wins", "total_losses", "total_pushes",
                    "total_surrenders", "total_blackjacks", "current", "house_revealed", "round_active"):
            setattr(game, key, data[key])
        game.shoe = Shoe.from_dict(data["shoe"])
        game.hands = [Hand.from_dict(h) for h in data["hands"]]
        game.house = Hand.from_dict(data["house"])
        return game

    # FUNCTION - Inicia la partida
    def play(self):
        ui.banner(self)
        input("👉 Presiona Enter para comenzar a jugar")
        ui.instructions()
        while self.can_bet():
            if not self.play_round():
                break
            if not ui.ask_continue():
                break
        ui.goodbye(self)

    # FUNCTION - Verifica si el usuario tiene el dinero suficiente
    def can_bet(self):
        if self.user_money < BET:
            print("⚠️ ¡No tienes suficiente dinero para apostar!")
            return False
        if self.house_money < BET:
            print("😱 ¡La casa no tiene suficiente dinero para pagar!")
            return False
        return True

    # FUNCTION - Juega una ronda
    def play_round(self):
        self.start_round()
        if self.round_active:
            if not self.player_turn():
                self.forfeit()
                return False
            self.finish_round()
        print("\n\nLa partida ha terminado")
        print("💵 Dinero del jugador: $", ui.money(self.user_money))
        return True

    # FUNCTION - Reparte una ronda nueva (queda activa si nadie tiene Blackjack)
    def start_round(self):
        self.prepare_shoe()
        self.user_money -= BET
        self.hands = [Hand(BET)]
        self.house = Hand()
        self.current = 0
        self.house_revealed = False
        self.round_active = True
        # Reparte las cartas
        print("\n⏳ Repartiendo cartas...\n💰 Apuesta: $", BET)
        for _ in range(2):
            self.deal(self.hands[0])
            self.deal(self.house)
        # Verifica si hay Blackjack
        if self.check_blackjacks():
            self.round_active = False
        else:
            ui.show_cards(self)

    # FUNCTION - Juega la casa y liquida la ronda
    def finish_round(self):
        self.settle_round()
        self.round_active = False

    # FUNCTION - Prepara el mazo
    def prepare_shoe(self):
        if RESHUFFLE_EVERY_HAND:
            self.shoe.shuffle()
        elif self.shoe.needs_shuffle(RESHUFFLE_THRESHOLD):
            print("🔀 Quedan pocas cartas, barajando el mazo...")
            self.shoe.shuffle()

    # FUNCTION - Cartas en juego
    def cards_in_play(self):
        return [c for h in self.hands for c in h.cards] + self.house.cards

    # FUNCTION - Reparte una carta
    def deal(self, hand, announce=False):
        card = self.shoe.draw(self.cards_in_play())
        hand.add(card)
        if announce:
            print("🃏 Nueva carta: ", card)
        return card

    # FUNCTION - Cartas no vistas
    def unseen_cards(self):
        hidden = [] if self.house_revealed else self.house.cards[1:2]
        return self.shoe.cards + hidden

    # FUNCTION - Apuestas en juego
    def bets_in_play(self):
        return sum(h.bet for h in self.hands) if self.round_active else 0

    # FUNCTION - Mano que se está jugando
    def current_hand(self):
        return self.hands[self.current]

    # FUNCTION - Avanza a la siguiente mano sin terminar (False si ya no quedan)
    def next_hand(self):
        while self.current < len(self.hands) and self.hands[self.current].done:
            self.current += 1
            if self.current < len(self.hands) and not self.hands[self.current].done:
                print(f"\n👉 Ahora juegas la mano {self.current + 1}")
                ui.show_cards(self)
        return self.current < len(self.hands)

    # FUNCTION - Turno del jugador
    def player_turn(self):
        while self.next_hand():
            hand = self.current_hand()
            if len(self.hands) == 1:
                prompt = "\n¿Qué deseas hacer? "
            else:
                prompt = f"\n¿Qué deseas hacer con la mano {self.current + 1}? "
            parts = input(prompt).strip().lower().split()
            if not parts:
                continue
            move, *args = parts

            if move == "balance":
                ui.print_balance(self)
            elif move == "resumen":
                ui.print_resumen(self)
            elif move == "mazo":
                ui.deck(self.unseen_cards())
            elif move == "prob":
                self.prob(hand, args[0] if args else None)
            elif move == "ayuda":
                ui.instructions()
            elif move == "salir":
                return False
            elif move in MOVES:
                self.play_move(MOVES[move])
            else:
                print("⚠️ ¡Opción inválida! Escribe 'ayuda' para ver las opciones.")
        return True

    # FUNCTION - Aplica una jugada a la mano actual (False si no estaba permitida)
    def play_move(self, move):
        hand = self.current_hand()
        if move == "hit":
            return self.hit(hand)
        if move == "stand":
            return self.stand(hand)
        if move == "double":
            return self.double(hand)
        if move == "split":
            return self.split(hand)
        if move == "surrender":
            return self.surrender(hand)
        raise ValueError(f"Jugada desconocida: {move}")

    # FUNCTION - Pedir carta
    def hit(self, hand):
        self.deal(hand, announce=True)
        ui.show_cards(self)
        print("🃏 Suma total: ", hand.value)
        if hand.is_bust:
            print("💥 ¡Te pasaste de 21!")
            hand.done = True
        elif hand.value == 21:
            print("🎯 ¡21! Te plantas automáticamente.")
            hand.done = True
        return True

    # FUNCTION - Plantarse
    def stand(self, hand):
        print("✋ Te plantas con ", hand.value)
        hand.done = True
        return True

    # FUNCTION - Doblar apuesta
    def double(self, hand):
        if not hand.is_fresh:
            print("⚠️ ¡No puedes hacer doble después de hit!")
            return False
        if self.user_money < hand.bet:
            print("⚠️ ¡No tienes suficiente dinero para doblar!")
            return False
        self.user_money -= hand.bet
        hand.bet *= 2
        print("💰 ¡Doblas tu apuesta! Ahora juegas $", hand.bet, "y recibes solo una carta.")
        self.hit(hand)
        hand.done = True
        return True

    # FUNCTION - Dividir manos
    def split(self, hand):
        if len(self.hands) > 1:
            print("⚠️ ¡Solo puedes hacer split una vez por mano!")
            return False
        if not hand.can_split():
            print("⚠️ ¡Solo puedes hacer split con tus 2 primeras cartas y si valen lo mismo!")
            return False
        if self.user_money < hand.bet:
            print("⚠️ ¡No tienes suficiente dinero para hacer split!")
            return False
        self.user_money -= hand.bet
        new_hand = Hand(hand.bet)
        new_hand.add(hand.cards.pop())
        hand.from_split = new_hand.from_split = True
        self.hands.append(new_hand)
        print("✂️ ¡Separas tu mano en dos! Apuesta extra de $", new_hand.bet)
        # Con Ases divididos solo se recibe una carta por mano
        aces = hand.cards[0].rank == 'A'
        for h in self.hands:
            self.deal(h)
            if aces or h.value == 21:
                h.done = True
        if aces:
            print("🅰️ Split de Ases: recibes una sola carta en cada mano.")
        ui.show_cards(self)
        return True

    # FUNCTION - Rendirse
    def surrender(self, hand):
        if not hand.is_fresh or len(self.hands) > 1:
            print("⚠️ ¡Solo puedes rendirte como primera jugada y sin haber hecho split!")
            return False
        print("🏳️ Te rindes: recuperas la mitad de tu apuesta.")
        hand.surrendered = True
        hand.done = True
        return True

    # FUNCTION - Calcula probabilidades sobre las cartas sin ver (ValueError si X no es válido)
    def probabilities(self, hand, arg=None):
        unseen = self.unseen_cards()
        bust = sum(1 for c in unseen if hand_value(hand.cards + [c]) > 21)
        result = {"total": len(unseen), "x": None, "low": 0, "bust": bust}
        if arg is None:
            return result
        arg = str(arg).lower()
        x = LETTER_VALUES.get(arg) or (int(arg) if arg.isdigit() else None)
        if x is None or not 1 <= x <= 11:
            raise ValueError("Uso: prob X  (X entre 1 y 11, o A/J/Q/K). El As cuenta como 1.")
        result["x"] = x
        result["low"] = sum(1 for c in unseen if c.low_value <= x)
        return result

    # FUNCTION - Probabilidad
    def prob(self, hand, arg):
        try:
            ui.print_prob(**self.probabilities(hand, arg))
        except ValueError as e:
            print("⚠️", e)

    # FUNCTION - Datos del balance
    def balance(self):
        in_play = self.bets_in_play()
        diff = self.user_money + in_play - INITIAL_USER_MONEY
        return {
            "user_money": ui.money(self.user_money),
            "bet_in_play": ui.money(in_play),
            "house_money": ui.money(self.house_money),
            "total_gain": ui.money(max(diff, 0)),
            "total_loss": ui.money(max(-diff, 0)),
            "net_profit": ui.money(diff),
            "profit_per_bet": ui.money(diff / self.total_hands) if self.total_hands else None,
        }

    # FUNCTION - Datos del resumen de apuestas
    def summary(self):
        n = self.total_hands
        pct = lambda k: round(k / n * 100, 1) if n else 0.0
        return {
            "hands": n,
            "wins": self.total_wins,
            "blackjacks": self.total_blackjacks,
            "losses": self.total_losses,
            "pushes": self.total_pushes,
            "surrenders": self.total_surrenders,
            "win_pct": pct(self.total_wins),
            "loss_pct": pct(self.total_losses),
            "push_pct": pct(self.total_pushes),
        }

    # FUNCTION - Verificar Blackjack
    def check_blackjacks(self):
        hand = self.hands[0]
        user_bj, house_bj = hand.is_blackjack, self.house.is_blackjack
        if not (user_bj or house_bj):
            return False
        self.house_revealed = True
        ui.show_cards(self)
        if user_bj and house_bj:
            print("🎩 ¡Ambos tienen Blackjack!")
            print("🟰 PUSH")
            self._resolve(hand, "push")
        elif user_bj:
            print("🎩 ¡Felicidades! Tienes Blackjack")
            print("✅ USER WINS!  💰 Pago:", "3:2" if BLACKJACK_PAYOUT == 1.5 else f"{BLACKJACK_PAYOUT}:1")
            self._resolve(hand, "blackjack")
        else:
            print("🎩 ¡La casa tiene Blackjack!")
            print("❌ HOUSE WINS!")
            self._resolve(hand, "loss")
        return True

    # FUNCTION - Turno de la casa
    def house_turn(self):
        self.house_revealed = True
        print("\n🎰 Turno de la Casa...")
        print("🂠 La carta oculta era: ", self.house.cards[1])
        print("🃏 Suma total: ", self.house.value)
        while self.house.value < HOUSE_BREAKPOINT:
            card = self.deal(self.house)
            print("🃏 La casa saca: ", card)
            print("🃏 Suma total: ", self.house.value)
        if self.house.is_bust:
            print("❎ HOUSE BUSTED!")

    # FUNCTION - Revisión final
    def settle_round(self):
        alive = [h for h in self.hands if not h.is_bust and not h.surrendered]
        if alive:
            self.house_turn()
        else:
            self.house_revealed = True
        ui.show_cards(self)
        print()
        split = len(self.hands) > 1
        for i, hand in enumerate(self.hands):
            label = f"Mano {i + 1}: " if split else ""
            if hand.surrendered:
                result, msg = "surrender", "🏳️ SURRENDER"
            elif hand.is_bust:
                result, msg = "loss", "❌ USER BUSTED!"
            elif self.house.is_bust or hand.value > self.house.value:
                result, msg = "win", "✅ USER WINS!"
            elif hand.value < self.house.value:
                result, msg = "loss", "❌ HOUSE WINS!"
            else:
                result, msg = "push", "🟰 PUSH"
            print(f"{label}{msg}")
            self._resolve(hand, result)

    # FUNCTION - Abandonar
    def forfeit(self):
        lost = sum(h.bet for h in self.hands)
        print("🏃 Abandonaste la mano en curso, pierdes la apuesta: $", ui.money(lost))
        for h in self.hands:
            self._resolve(h, "loss")
        self.round_active = False

    # FUNCTION - Actualiza saldos y estadísticas
    def _resolve(self, hand, result):
        hand.result = result
        stake = hand.bet
        if result == "blackjack":
            prize = stake * BLACKJACK_PAYOUT
            self.user_money += stake + prize
            self.house_money -= prize
            self.total_wins += 1
            self.total_blackjacks += 1
        elif result == "win":
            self.user_money += stake * 2
            self.house_money -= stake
            self.total_wins += 1
        elif result == "push":
            self.user_money += stake
            self.total_pushes += 1
        elif result == "surrender":
            self.user_money += stake / 2
            self.house_money += stake / 2
            self.total_surrenders += 1
        else:
            self.house_money += stake
            self.total_losses += 1
        self.total_hands += 1
