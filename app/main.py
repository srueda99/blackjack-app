from game import Blackjack

def main():
    try:
        Blackjack().play()
    except (KeyboardInterrupt, EOFError):
        print("\n👋 ¡Hasta luego!")

if __name__ == "__main__":
    main()