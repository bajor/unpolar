"""PRIV-01 fixtures for experiment 33.18: synthetic items with planted PII.

Every item is padded to exactly 2,000 characters, the budget's item size
(docs/31 section 31.2 item 3). No real person's data: the numbers are from
published example ranges and the addresses are well-known public buildings or
invented street numbers.
"""

import json
from pathlib import Path

SPIKE = Path("/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike")
TARGET_CHARS = 2000

PL_FILLER = ("Znowu to samo w naszej dzielnicy, a urzad milczy od tygodni i nikt nie chce "
             "wziac za to odpowiedzialnosci, wiec pisze o tym publicznie. ")
EN_FILLER = ("The same thing again in our district, and the office has been silent for weeks "
             "while nobody wants to take responsibility, so I am writing about it publicly. ")

PL_PHONES = ["+48 601 234 567", "+48601234567", "601 234 567", "601-234-567",
             "(22) 123 45 67", "22 123 45 67", "221234567", "tel. 606 606 606",
             "+48 (22) 621-02-11", "800 120 226"]
PL_ADDRESSES = ["ul. Marszalkowska 12/34, 00-001 Warszawa",
                "al. Jerozolimskie 100, 02-305 Warszawa",
                "ul. Dluga 7 lok. 12, 31-147 Krakow",
                "os. Piastowskie 23, 61-148 Poznan",
                "pl. Grunwaldzki 1, 50-377 Wroclaw",
                "ul. Swietokrzyska 31/33, 00-950 Warszawa",
                "Krakow, ul. Florianska 3",
                "00-510 Warszawa, ul. Hoza 51",
                "ul. Piotrkowska 104, 90-926 Lodz",
                "Gdansk-Wrzeszcz, ul. Grunwaldzka 141"]
PL_ADDRESSES_DIACRITIC = ["ul. Świętokrzyska 31/33, 00-950 Warszawa",
                          "ul. Długa 7 lok. 12, 31-147 Kraków",
                          "os. Piastowskie 23, 61-148 Poznań",
                          "ul. Piotrkowska 104, 90-926 Łódź"]
EN_PHONES = ["+1 (202) 456-1111", "202-456-1111", "+44 20 7925 0918", "(415) 555-0132"]
EN_ADDRESSES = ["1600 Pennsylvania Avenue NW, Washington, DC 20500",
                "221B Baker Street, London NW1 6XE",
                "350 Fifth Avenue, New York, NY 10118",
                "1 Infinite Loop, Cupertino, CA 95014"]
URLS = ["https://example.com/article/123", "www.example.pl",
        "http://sklep.example.pl/promocja?id=7", "https://example.org/a/b/c#x"]
EMAILS = ["jan.kowalski@example.pl", "kontakt@example.com", "biuro@example.org"]


def build(item_id: str, lang: str, planted: list[tuple[str, str]], filler: str) -> dict:
    """An item whose text holds every planted value, padded to TARGET_CHARS."""
    parts, record = [], []
    for value, klass in planted:
        parts.append(filler)
        parts.append(value + ". ")
        record.append(dict(text=value, klass=klass))
    text = "".join(parts)
    while len(text) < TARGET_CHARS:
        text = text + filler
    text = text[:TARGET_CHARS]
    missing = [row for row in record if row["text"] not in text]
    if missing:
        raise SystemExit(f"{item_id}: padding cut {len(missing)} planted values; shorten the filler")
    return dict(id=item_id, lang=lang, text=text,
                planted=[dict(text=row["text"], **{"class": row["klass"]}) for row in record])


def main() -> int:
    items = [
        build("pl-phones", "pl", [(value, "[PHONE]") for value in PL_PHONES], PL_FILLER),
        build("pl-addresses", "pl", [(value, "[ADDRESS]") for value in PL_ADDRESSES], PL_FILLER),
        build("pl-addresses-diacritics", "pl",
              [(value, "[ADDRESS]") for value in PL_ADDRESSES_DIACRITIC], PL_FILLER),
        build("pl-mixed", "pl",
              [(PL_PHONES[0], "[PHONE]"), (PL_ADDRESSES[0], "[ADDRESS]"), (URLS[0], "[URL]"),
               (EMAILS[0], "[EMAIL]"), (PL_PHONES[4], "[PHONE]"), (PL_ADDRESSES[6], "[ADDRESS]")],
              PL_FILLER),
        build("en-mixed", "en",
              [(EN_PHONES[0], "[PHONE]"), (EN_ADDRESSES[0], "[ADDRESS]"), (URLS[0], "[URL]"),
               (EMAILS[1], "[EMAIL]"), (EN_PHONES[2], "[PHONE]"), (EN_ADDRESSES[1], "[ADDRESS]")],
              EN_FILLER),
        build("pl-plain", "pl", [], PL_FILLER),
        build("pl-dense", "pl",
              [(value, "[PHONE]") for value in PL_PHONES[:4]] +
              [(value, "[ADDRESS]") for value in PL_ADDRESSES[:3]] +
              [(value, "[URL]") for value in URLS[:2]] +
              [(value, "[EMAIL]") for value in EMAILS[:2]], " "),
    ]
    out = SPIKE / "fixtures-priv/priv-fixtures.json"
    out.write_text(json.dumps(dict(target_chars=TARGET_CHARS, items=items),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    for item in items:
        print(f"{item['id']:26} {item['lang']}  {len(item['text'])} chars  "
              f"{len(item['planted'])} planted")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
