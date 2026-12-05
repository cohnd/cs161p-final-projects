def banner(title):
    line = "=" * (len(title) + 8)
    return f"{line}\n    {title}\n{line}"


def load_words(path):
    with open(path) as f:
        return [w.strip().lower() for w in f if w.strip()]


def ask_yes_no(prompt):
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please answer y or n.")
