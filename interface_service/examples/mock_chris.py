"""Mock of Chris' agents as standalone program: sends random washing protocols whenever a slot is free.

The service started with --sim has the same mock built in (Start button in its GUI).

    python mock_chris.py --url http://localhost:8100
"""

import argparse
import logging

from interface_service.sim.mock_chris import MAX_WASHES, MockChris


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8100")
    parser.add_argument("--poll", type=float, default=0.25, help="seconds between two capacity checks")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--max-washes", type=int, default=MAX_WASHES)
    parser.add_argument("--max-rpm", type=int, default=2000, help="highest rotor speed (the real BlueWasher: 2000)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    MockChris(args.url, args.poll, args.seed, max_washes=args.max_washes, max_rpm=args.max_rpm).run_forever()


if __name__ == "__main__":
    main()
