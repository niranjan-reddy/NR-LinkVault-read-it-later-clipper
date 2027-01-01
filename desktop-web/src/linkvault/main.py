"""Application command-line entry point."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="linkvault")
    parser.add_argument("--headless", action="store_true", help="Run without a desktop window")
    parser.parse_args()
    parser.error("The desktop and headless applications are not implemented yet.")


if __name__ == "__main__":
    main()