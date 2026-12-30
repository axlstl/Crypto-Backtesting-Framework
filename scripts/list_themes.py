import sys

from crypto_backtester.data import ApiSource


def main() -> None:
    word = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    for theme in ApiSource.from_env().list_themes():
        if word in theme:
            print(theme)


if __name__ == "__main__":
    main()
