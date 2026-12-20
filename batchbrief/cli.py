import json
import sys

from .core import plan


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read(8193))
        if type(payload) is not dict or "now" in payload:
            raise ValueError()
        print(json.dumps(plan(**payload), separators=(",", ":")))
    except (ValueError, TypeError, RecursionError):
        sys.exit(
            "Invalid input. Supply one JSON object with provider, targets and optional quota fields."
        )


if __name__ == "__main__":
    main()
