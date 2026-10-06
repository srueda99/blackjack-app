# Variables de apuesta
INITIAL_USER_MONEY = 1000
INITIAL_HOUSE_MONEY = 1_000_000
BET = 10
BLACKJACK_PAYOUT = 1.5

# Variables del juego
HOUSE_BREAKPOINT = 17       # La casa pide carta mientras tenga menos de esto
STACKS = 1                  # Número de barajas en el mazo
RESHUFFLE_EVERY_HAND = True # True: mazo nuevo en cada mano. False: el mazo se va gastando
RESHUFFLE_THRESHOLD = 0.25  # Si RESHUFFLE_EVERY_HAND es False, baraja cuando quede menos de este %