"""CLI: python -m app.demo seed [--profile walkthrough|analytics] | reset --confirm-fictional-data"""

from __future__ import annotations

import argparse

from app.data.database import get_session_factory
from app.demo import analytics_fixture
from app.demo.seed import reset, seed


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.demo", description="Fiktive demodata")
    sub = parser.add_subparsers(dest="command", required=True)
    seed_cmd = sub.add_parser("seed", help="Opret manglende demo-steder og -konti (overskriver intet)")
    seed_cmd.add_argument(
        "--profile", default="walkthrough", choices=["walkthrough", "analytics"],
        help="analytics: indlæs desuden analysens kontrolfixture (seks fiktive sager i marts 2026)",
    )
    reset_cmd = sub.add_parser("reset", help="Slet alle data og indlæs demo-data igen (kun DEMO_MODE)")
    reset_cmd.add_argument("--confirm-fictional-data", action="store_true", required=True)
    args = parser.parse_args()

    with get_session_factory()() as db:
        result = seed(db) if args.command == "seed" else reset(db)
        if args.command == "seed" and args.profile == "analytics":
            result |= analytics_fixture.load(db)
    print(" ".join(f"{k}={v}" for k, v in result.items()))


if __name__ == "__main__":
    main()
