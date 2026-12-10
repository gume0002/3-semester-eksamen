"""CLI: python -m app.demo seed [--profile walkthrough|analytics|load] | reset --confirm-fictional-data"""

from __future__ import annotations

import argparse

from app.data.database import get_session_factory
from app.demo import analytics_fixture, load_fixture
from app.demo.seed import reset, seed


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.demo", description="Fiktive demodata")
    sub = parser.add_subparsers(dest="command", required=True)
    seed_cmd = sub.add_parser("seed", help="Opret manglende demo-steder og -konti (overskriver intet)")
    seed_cmd.add_argument(
        "--profile", default="walkthrough", choices=["walkthrough", "analytics", "load"],
        help="analytics: indlæs desuden analysens kontrolfixture (seks fiktive sager i marts 2026). "
             "load: indlæs desuden belastningsfixturen (ca. 3.000 fiktive sager over 12 måneder)",
    )
    seed_cmd.add_argument("--inquiries", type=int, default=load_fixture.DEFAULT_INQUIRIES,
                          help="Antal sager i belastningsfixturen (kun --profile load)")
    reset_cmd = sub.add_parser("reset", help="Slet alle data og indlæs demo-data igen (kun DEMO_MODE)")
    reset_cmd.add_argument("--confirm-fictional-data", action="store_true", required=True)
    args = parser.parse_args()

    with get_session_factory()() as db:
        result = seed(db) if args.command == "seed" else reset(db)
        if args.command == "seed" and args.profile == "analytics":
            result |= analytics_fixture.load(db)
        if args.command == "seed" and args.profile == "load":
            result |= load_fixture.load(db, args.inquiries)
    print(" ".join(f"{k}={v}" for k, v in result.items()))


if __name__ == "__main__":
    main()
