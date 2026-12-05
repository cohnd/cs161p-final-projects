# Example project: a tiny word-guessing game.
# Shows input(), a local module import, reading/writing files, time.sleep,
# clearing the screen and ANSI colours - all things student projects tend to use.
import os
import random
import time

from helpers import banner, load_words, ask_yes_no

GREEN, YELLOW, RESET = "\033[32m", "\033[33m", "\033[0m"


def play_round(word):
    hidden = ["_"] * len(word)
    tries = 6
    while tries and "_" in hidden:
        print(" ".join(hidden), f"   tries left: {tries}")
        guess = input("Guess a letter: ").strip().lower()
        if len(guess) != 1 or not guess.isalpha():
            print(YELLOW + "Please type a single letter." + RESET)
            continue
        if guess in word:
            for i, ch in enumerate(word):
                if ch == guess:
                    hidden[i] = ch
        else:
            tries -= 1
    won = "_" not in hidden
    print((GREEN + "You got it: " if won else YELLOW + "Out of tries! It was: ") + word + RESET)
    return won


def main():
    os.system("cls" if os.name == "nt" else "clear")
    print(banner("Word Guess"))
    name = input("What's your name? ").strip() or "player"
    words = load_words("data/words.txt")
    score = 0
    while True:
        print("Picking a word", end="")
        for _ in range(3):
            time.sleep(0.3)
            print(".", end="", flush=True)
        print()
        score += play_round(random.choice(words))
        if not ask_yes_no("Play again? (y/n) "):
            break
    with open("scores.txt", "a") as f:
        f.write(f"{name}: {score}\n")
    print(f"Thanks for playing, {name}! Score saved to scores.txt")


if __name__ == "__main__":
    main()
