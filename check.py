"""Controleert courses.json en maakt het bestand dat online komt.

python3 check.py                 alleen controleren
python3 check.py --out _site     controleren en _site/v1/courses.json maken

De app gebruikt dezelfde regels. Een lijst die hier niet door de controle komt,
zou de app ook weigeren.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path(__file__).with_name("courses.json")
PUBLISHED = "https://maartenpeels.github.io/pitch-putt-banen/v1/courses.json"

# Vanaf 100000 nummert de app de banen die spelers zelf toevoegen.
HIGHEST_ID = 99_999
MAX_BYTES = 500_000

TEXT_FIELDS = {
    "sortName": r".+",
    "street": r".+",
    "postalCode": r"[1-9]\d{3} [A-Z]{2}",
    "city": r".+",
    "phone": r"\+?[0-9][0-9 -]{7,}",
    "email": r"[^@\s]+@[^@\s]+\.[^@\s]+",
}
CHOICE_FIELDS = {
    "kind": ("pitch-putt", "shortgolf", "par3"),
    "access": ("permit", "handicap"),
}
LANDSCAPE = {
    "mood": ("day", "morning", "evening", "heath"),
    "background": ("hills", "dunes", "polder"),
    "trees": ("broadleaf", "conifer", "none"),
    "water": (True, False),
    "flag": ("red", "yellow", "blue", "purple"),
}
FIELDS = {"id", "name", "holes", "closed", "landscape", *CHOICE_FIELDS, *TEXT_FIELDS}


class InvalidList(Exception):
    pass


def _object(pairs):
    """Python houdt bij een dubbel veld zonder melding alleen het laatste."""
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise InvalidList(f'"{key}" staat twee keer in dezelfde baan: {dict(pairs)}')
    return dict(pairs)


def read(text):
    try:
        data = json.loads(text, object_pairs_hook=_object)
    except json.JSONDecodeError as error:
        raise InvalidList(
            f"Regel {error.lineno} is niet leesbaar. Kijk daar en op de regel "
            f"erboven of er een komma, aanhalingsteken of haakje mist of te veel "
            f"staat. ({error.msg})"
        )
    if not isinstance(data, dict) or not isinstance(data.get("courses"), list):
        raise InvalidList('Het bestand moet beginnen met { "courses": [')
    return data


def _is_text(value, pattern=r".+"):
    return (
        isinstance(value, str)
        and value == value.strip()
        and value.isprintable()
        and len(value) <= 100
        and re.fullmatch(pattern, value) is not None
    )


def _is_id(value):
    return type(value) is int and 1 <= value <= HIGHEST_ID


def _check_course(course, label):
    for field in course.keys() - FIELDS:
        yield f'{label}: het veld "{field}" bestaat niet.'
    if not _is_id(course.get("id")):
        yield f'{label}: "id" moet een heel getal van 1 tot en met {HIGHEST_ID} zijn.'
    if not _is_text(course.get("name")):
        yield f'{label}: "name" ontbreekt, is te lang of heeft spaties aan het begin of eind.'
    if type(course.get("holes")) is not int or course["holes"] not in (9, 18):
        yield f'{label}: "holes" moet 9 of 18 zijn, zonder aanhalingstekens.'
    if type(course.get("closed", False)) is not bool:
        yield f'{label}: "closed" moet true of false zijn, zonder aanhalingstekens.'
    if "kind" not in course:
        yield f'{label}: "kind" ontbreekt.'
    for field, options in CHOICE_FIELDS.items():
        if field in course and course[field] not in options:
            yield f'{label}: "{field}" moet een van deze zijn: {", ".join(options)}.'
    for field, pattern in TEXT_FIELDS.items():
        if field in course and not _is_text(course[field], pattern):
            yield (
                f'{label}: "{field}" klopt niet: {course[field]!r}. '
                "Weet je het niet, laat de regel dan weg."
            )
    if "landscape" in course:
        yield from _check_landscape(course["landscape"], label)


def _check_landscape(landscape, label):
    if not isinstance(landscape, dict):
        yield f'{label}: "landscape" moet tussen {{ en }} staan.'
        return
    for layer, value in landscape.items():
        options = LANDSCAPE.get(layer)
        if options is None:
            yield f'{label}: "landscape" kent geen "{layer}".'
        # Het type telt mee, want in Python is 0 gelijk aan False.
        elif not any(type(value) is type(option) and value == option for option in options):
            choices = ", ".join(json.dumps(option) for option in options)
            yield f'{label}: "{layer}" moet een van deze zijn: {choices}.'


def check(data, published=()):
    """Geeft alle fouten. [published] zijn de banen die nu online staan."""
    problems = [
        f'Het veld "{field}" hoort hier niet.' for field in data.keys() - {"courses"}
    ]
    courses = data["courses"]
    ids, names = {}, {}
    known_ids = [
        course["id"]
        for course in [*courses, *published]
        if isinstance(course, dict) and _is_id(course.get("id"))
    ]
    next_id = max(known_ids, default=0) + 1

    for index, course in enumerate(courses, start=1):
        if not isinstance(course, dict):
            problems.append(f"Baan {index} in de lijst is geen baan.")
            continue
        label = f"{course.get('name') or 'Zonder naam'} (baan {index} in de lijst)"
        problems += _check_course(course, label)

        if _is_id(id_ := course.get("id")):
            if id_ in ids:
                problems.append(
                    f"{label}: nummer {id_} is al van {ids[id_]}. Neem {next_id}."
                )
            ids.setdefault(id_, course.get("name"))
        if isinstance(name := course.get("name"), str):
            if name.lower() in names:
                problems.append(f"{label}: deze naam staat twee keer in de lijst.")
            names[name.lower()] = id_

    for course in published:
        if course["id"] not in ids:
            problems.append(
                f"{course['name']} (nummer {course['id']}) is verdwenen. Zet de baan "
                'terug, met "closed": true als hij echt dicht is.'
            )
    return problems


def get_published(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.load(response)["courses"]
    except urllib.error.HTTPError as error:
        # Voor de allereerste keer staat er nog niets online.
        if error.code == 404:
            return []
        raise


def to_text(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build(data, now):
    updated = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    return to_text({"updated": updated, **data})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--published", default=PUBLISHED)
    args = parser.parse_args()

    try:
        data = read(SOURCE.read_text(encoding="utf-8"))
        problems = check(data, get_published(args.published))
        text = build(data, datetime.now(timezone.utc))
        if len(text.encode()) > MAX_BYTES:
            problems.append(f"Het bestand is groter dan {MAX_BYTES} bytes.")
    except InvalidList as error:
        problems = [str(error)]

    if problems:
        for problem in problems:
            # Zo laat GitHub de fout bovenaan het overzicht en in de mail zien.
            print("::error file=courses.json::" + " ".join(problem.split()))
        sys.exit(1)

    print(f"{len(data['courses'])} banen, alles klopt.")
    if args.out:
        target = args.out / "v1" / "courses.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
