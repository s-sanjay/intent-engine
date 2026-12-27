"""The original checkout function and its JSON Lines adapter."""
import json
import sys


def ships_free(subtotal):
    return subtotal >= 50


if __name__ == "__main__":
    for line in sys.stdin:
        subtotal = json.loads(line)["subtotal"]
        print(json.dumps({"output": ships_free(subtotal)}))
