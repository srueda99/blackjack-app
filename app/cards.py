import random
from collections import Counter
from dataclasses import dataclass

SUITS = ['hearts', 'diamonds', 'clubs', 'spades']
SUIT_ICONS = {'hearts': '♥️', 'diamonds': '♦️', 'clubs': '♣️', 'spades': '♠️'}
RANKS = ['A', 2, 3, 4, 5, 6, 7, 8, 9, 10, 'J', 'Q', 'K']
VALUES = {**{n: n for n in range(2, 11)}, 'J': 10, 'Q': 10, 'K': 10, 'A': 11}

# CLASS - Carta
@dataclass(frozen=True)
class Card:
    rank: object
    suit: str
    # Calcula el valor de la carta
    @property
    def value(self):
        return VALUES[self.rank]
    # Valor bajo del As (1)
    @property
    def low_value(self):
        return 1 if self.rank == 'A' else self.value
    # Imprime la carta
    def __str__(self):
        return f"{self.rank}{SUIT_ICONS[self.suit]}"

# CLASS - Mazo
class Shoe:
    def __init__(self, stacks=1):
        self.stacks = stacks
        self.cards = []
        self.shuffle()
    # Crea un mazo completo
    def _full_deck(self):
        return [Card(r, s) for _ in range(self.stacks) for s in SUITS for r in RANKS]
    # Baraja las cartas que no están en la mesa
    def shuffle(self, exclude=()):
        remaining = Counter(self._full_deck()) - Counter(exclude)
        self.cards = list(remaining.elements())
        random.shuffle(self.cards)
    # Saca una carta del mazo
    def draw(self, in_play=()):
        if not self.cards:
            print("🔀 ¡Se acabaron las cartas! Barajando de nuevo...")
            self.shuffle(exclude=in_play)
        return self.cards.pop()
    # Verifica si es necesario barajar
    def needs_shuffle(self, threshold):
        return len(self.cards) < threshold * self.stacks * len(SUITS) * len(RANKS)

# CLASS - Mano
class Hand:
    def __init__(self, bet=0):
        self.cards = []
        self.bet = bet
        self.done = False
        self.from_split = False
        self.surrendered = False
        self.result = None
    # Añade una carta a la mano
    def add(self, card):
        self.cards.append(card)
    # Calcula el valor de la mano
    @property
    def value(self):
        return hand_value(self.cards)
    # Verifica si la mano se pasó de 21
    @property
    def is_bust(self):
        return self.value > 21
    # Verifica si la mano es Blackjack
    @property
    def is_blackjack(self):
        return len(self.cards) == 2 and self.value == 21 and not self.from_split
    # Verifica si la mano es nueva
    @property
    def is_fresh(self):
        return len(self.cards) == 2
    # Verifica si se puede hacer split
    def can_split(self):
        return self.is_fresh and self.cards[0].value == self.cards[1].value
    # Imprime la mano
    def __str__(self):
        return "  ".join(str(c) for c in self.cards)

# FUNCTION - Mano actual
def hand_value(cards):
    # Suma los valores de las cartas
    total = sum(c.value for c in cards)
    aces = sum(1 for c in cards if c.rank == 'A')
    # Si se pasa de 21, reduce el valor de los ases
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total