import urllib.request
from pathlib import Path

import cards

ART_DIR = Path(__file__).resolve().parents[1] / "paper" / "art"


def main():
    ART_DIR.mkdir(exist_ok=True)
    for code in cards.MACHINE:
        # the image host refuses the default urllib client name
        request = urllib.request.Request(
            f"https://images.ygoprodeck.com/images/cards/{code}.jpg", headers={"User-Agent": "ygo-turing"}
        )
        with urllib.request.urlopen(request) as response:
            (ART_DIR / f"{code}.jpg").write_bytes(response.read())
    print(f"saved {len(cards.MACHINE)} card images to {ART_DIR}")


if __name__ == "__main__":
    main()
