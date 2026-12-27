"""Compare two ports of the same token-counting operation."""
import argparse
import json
import sys


def count(text, naive):
    if naive:
        return len(text.split())
    # Rust char::is_ascii_whitespace accepts these five characters.
    # Vertical tab and nonbreaking space stay inside a token.
    in_word, result = False, 0
    for char in text:
        if char in " \t\n\f\r":
            in_word = False
        elif not in_word:
            result += 1
            in_word = True
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--naive", action="store_true")
    args = parser.parse_args()
    for line in sys.stdin:
        text = "A" + chr(json.loads(line)["separator"]) + "B"
        print(json.dumps({"output": count(text, args.naive)}))
