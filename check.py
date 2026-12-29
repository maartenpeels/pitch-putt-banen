"""Checks courses.json and makes the file that goes online.

python3 check.py                 only check
python3 check.py --out _site     check and make _site/v1/courses.json

The app refuses a list with a wrong id, name or number of holes, a double id or
a missing course. Never change what an existing field means: older apps keep
reading v1. The address is in the app too, so never rename this repository.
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

# From 100000 the app numbers the courses that players add themselves.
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
# Where the course is on the map, in degrees. Optional, but both or neither.
LOCATION_FIELDS = {
    "lat": (50.7, 53.6),
    "lon": (3.3, 7.3),
}
LANDSCAPE = {
    "mood": ("day", "morning", "evening", "heath"),
    "background": ("hills", "dunes", "polder"),
    "trees": ("broadleaf", "conifer", "none"),
    "water": (True, False),
    "flag": ("red", "yellow", "blue", "purple"),
}
FIELDS = {
    "id", "name", "holes", "closed", "landscape",
    *CHOICE_FIELDS, *TEXT_FIELDS, *LOCATION_FIELDS,
}


class InvalidList(Exception):
    pass


def _object(pairs):
    """Python silently keeps only the last one of a double field."""
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise InvalidList(f'"{key}" is in the same course twice: {dict(pairs)}')
    return dict(pairs)


def read(text):
    try:
        data = json.loads(text, object_pairs_hook=_object)
    except json.JSONDecodeError as error:
        raise InvalidList(
            f"Line {error.lineno} is not readable. Look there and on the line above "
            f"for a missing or extra comma, quote or bracket. ({error.msg})"
        )
    if not isinstance(data, dict) or not isinstance(data.get("courses"), list):
        raise InvalidList('The file must start with { "courses": [')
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
        yield f'{label}: there is no field "{field}".'
    if not _is_id(course.get("id")):
        yield f'{label}: "id" must be a whole number from 1 to {HIGHEST_ID}.'
    if not _is_text(course.get("name")):
        yield f'{label}: "name" is missing, too long, or starts or ends with a space.'
    if type(course.get("holes")) is not int or course["holes"] not in (9, 18):
        yield f'{label}: "holes" must be 9 or 18, without quotes.'
    if type(course.get("closed", False)) is not bool:
        yield f'{label}: "closed" must be true or false, without quotes.'
    if "kind" not in course:
        yield f'{label}: "kind" is missing.'
    for field, options in CHOICE_FIELDS.items():
        if field in course and course[field] not in options:
            yield f'{label}: "{field}" must be one of these: {", ".join(options)}.'
    for field, pattern in TEXT_FIELDS.items():
        if field in course and not _is_text(course[field], pattern):
            yield (
                f'{label}: "{field}" is wrong: {course[field]!r}. '
                "Leave it out if you do not know it."
            )
    for field, (lowest, highest) in LOCATION_FIELDS.items():
        if field in course and not (
            type(course[field]) in (int, float) and lowest <= course[field] <= highest
        ):
            yield (
                f'{label}: "{field}" must be a number from {lowest} to {highest}, '
                "without quotes."
            )
    if ("lat" in course) != ("lon" in course):
        yield f'{label}: "lat" and "lon" belong together. Fill in both or neither.'
    if "landscape" in course:
        yield from _check_landscape(course["landscape"], label)


def _check_landscape(landscape, label):
    if not isinstance(landscape, dict):
        yield f'{label}: "landscape" must be between {{ and }}.'
        return
    for layer, value in landscape.items():
        options = LANDSCAPE.get(layer)
        if options is None:
            yield f'{label}: "landscape" has no "{layer}".'
        # The type counts, because in Python 0 equals False.
        elif not any(type(value) is type(option) and value == option for option in options):
            choices = ", ".join(json.dumps(option) for option in options)
            yield f'{label}: "{layer}" must be one of these: {choices}.'


def check(data, published=()):
    """Returns all problems. `published` are the courses that are online now."""
    problems = [
        f'The field "{field}" does not belong here.' for field in data.keys() - {"courses"}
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
            problems.append(f"Course {index} in the list is not a course.")
            continue
        label = f"{course.get('name') or 'No name'} (course {index} in the list)"
        problems += _check_course(course, label)

        if _is_id(id_ := course.get("id")):
            if id_ in ids:
                problems.append(
                    f"{label}: id {id_} already belongs to {ids[id_]}. Use {next_id}."
                )
            ids.setdefault(id_, course.get("name"))
        if isinstance(name := course.get("name"), str):
            if name.lower() in names:
                problems.append(f"{label}: this name is in the list twice.")
            names[name.lower()] = id_

    for course in published:
        if course["id"] not in ids:
            problems.append(
                f"{course['name']} (id {course['id']}) is gone. Put it back, with "
                '"closed": true if it has closed for good.'
            )
    return problems


def get_published(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.load(response)["courses"]
    except urllib.error.HTTPError as error:
        # Before the first time, nothing is online yet.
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
            problems.append(f"The file is larger than {MAX_BYTES} bytes.")
    except InvalidList as error:
        problems = [str(error)]

    if problems:
        for problem in problems:
            # GitHub shows lines like this at the top of the run.
            print("::error file=courses.json::" + " ".join(problem.split()))
        sys.exit(1)

    print(f"{len(data['courses'])} courses, all good.")
    if args.out:
        target = args.out / "v1" / "courses.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
