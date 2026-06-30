#!/usr/bin/env python3
import argparse
import logging
import os
import sys

def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=fmt, stream=sys.stderr)

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="data-transformer",
        description=(
            "Multi-Source Candidate Data Transformer\n"
            "Merges candidate data from structured (CSV) and unstructured "
            "(GitHub) sources into a single canonical profile.\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    sources = p.add_argument_group("Sources (provide at least one)")
    sources.add_argument(
        "--csv",
        metavar="PATH",
        help="Path to the recruiter CSV file.",
    )
    sources.add_argument(
        "--github",
        metavar="USERNAME_OR_URL_OR_TXT",
        help=(
            "GitHub username (e.g. RiteshKumaran), profile URL, "
            "or path to a .txt file containing the username."
        ),
    )

    p.add_argument(
        "--name",
        metavar="CANDIDATE_NAME",
        help=(
            "Candidate name used to find the matching row in the CSV "
            "(fuzzy match). Defaults to the first CSV row."
        ),
    )
    p.add_argument(
        "--config",
        metavar="PATH",
        help=(
            "Path to output config JSON. Defaults to configs/default_config.json."
        ),
    )
    p.add_argument(
        "--output",
        metavar="PATH",
        help=(
            "Write JSON output to this file path. "
            "If omitted, prints to stdout."
        ),
    )
    p.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug-level logging.",
    )

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    _setup_logging(args.verbose)

    if not args.csv and not args.github:
        parser.error("At least one source is required: --csv and/or --github")

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)

    from src.pipeline import run
    from src.projector import MissingRequiredFieldError

    try:
        run(
            csv_path=args.csv,
            github_username=args.github,
            candidate_name=args.name,
            config_path=args.config,
            output_path=args.output,
            github_token=os.environ.get("GITHUB_TOKEN"),
        )
    except MissingRequiredFieldError as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
    except ValueError as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
