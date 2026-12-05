import random
import sys

import licensing


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    serials = set()
    while len(serials) < n:
        serials.add(f"{random.randint(100000, 999999)}")
    for s in sorted(serials):
        print(licensing.generate(s))


if __name__ == "__main__":
    main()