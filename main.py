import os
import sys

from dotenv import load_dotenv

from bot import Kwampus


def main():
    load_dotenv()
    token = os.environ.get("TOKEN")
    if not token:
        sys.exit("ERROR: TOKEN is not set. Add it to your .env file.")

    Kwampus().run(token)


if __name__ == "__main__":
    main()
