"""Maakt van een aanvraag (een issue) een wijziging die klaarstaat op een branch.

python3 request.py 12    aanvraag 12
python3 request.py       alle open aanvragen, opnieuw op basis van main

Iedereen kan een issue maken. De tekst ervan is dus niet te vertrouwen: hij gaat
nooit naar een shell, en komt alleen in het bestand als check.py hem goedkeurt.
"""

import difflib
import json
import re
import subprocess
import sys
from urllib.parse import urlencode

import check

REPOSITORY = "maartenpeels/pitch-putt-banen"
LABEL = "nieuwe baan"
# Staat onzichtbaar in de reactie, om die later terug te vinden en bij te werken.
MARKER = "<!-- aanvraag -->"
BOT = "github-actions[bot]"

QUESTIONS = {
    "Naam van de baan": "name",
    "Aantal holes": "holes",
    "Soort baan": "kind",
    "Wat heb je nodig om er te spelen?": "access",
    "Straat en huisnummer": "street",
    "Postcode": "postalCode",
    "Plaats": "city",
    "Telefoonnummer van de baan": "phone",
    "E-mailadres van de baan": "email",
}
ANSWERS = {
    "holes": {"9": 9, "18": 18},
    "kind": {
        "Pitch & putt": "pitch-putt",
        "Shortgolf": "shortgolf",
        "Par 3-baan van een golfclub": "par3",
    },
    "access": {
        "Niets, of dat weet ik niet": None,
        "Baanpermissie": "permit",
        "Handicap 54": "handicap",
    },
}


def parse(body):
    """De ingevulde velden, in de volgorde van QUESTIONS."""
    answers = {}
    for part in re.split(r"^### ", body.replace("\r\n", "\n"), flags=re.MULTILINE):
        question, _, answer = part.partition("\n")
        answer = answer.strip()
        if answer and answer != "_No response_":
            answers.setdefault(question.strip(), answer)

    course = {}
    for question, field in QUESTIONS.items():
        if (answer := answers.get(question)) is None:
            continue
        value = ANSWERS[field].get(answer, answer) if field in ANSWERS else answer
        if field == "postalCode":
            value = re.sub(r"^(\d{4})\s*([A-Z]{2})$", r"\1 \2", value.upper())
        if value is not None:
            course[field] = value
    return course


def next_id(courses):
    return max(course["id"] for course in courses) + 1


def similar(course, courses):
    """Banen die misschien dezelfde zijn, om met de hand na te kijken."""
    name = course["name"].lower()
    return [
        other
        for other in courses
        if other.get("postalCode", "") == course.get("postalCode")
        or difflib.SequenceMatcher(None, name, other["name"].lower()).ratio() > 0.75
    ]


def code(text):
    """Als code, zodat een naam geen link, plaatje of @vermelding kan worden."""
    return "`" + re.sub(r"[`|\s]+", " ", str(text)).strip()[:200] + "`"


def run(*command, **options):
    return subprocess.run(
        command, check=True, text=True, stdout=subprocess.PIPE, **options
    ).stdout


def comment(number, text):
    comments = json.loads(
        run("gh", "api", f"repos/{REPOSITORY}/issues/{number}/comments?per_page=100")
    )
    existing = next(
        (c for c in comments if c["user"]["login"] == BOT and MARKER in c["body"]), None
    )
    body = json.dumps({"body": f"{MARKER}\n{text}"})
    if existing is None:
        target = ("POST", f"repos/{REPOSITORY}/issues/{number}/comments")
    elif existing["body"] == f"{MARKER}\n{text}":
        return
    else:
        target = ("PATCH", f"repos/{REPOSITORY}/issues/comments/{existing['id']}")
    run("gh", "api", "-X", target[0], target[1], "--input", "-", input=body)


def push(number, data):
    branch = f"baan/issue-{number}"
    check.SOURCE.write_text(check.to_text(data), encoding="utf-8")
    run("git", "checkout", "-q", "-B", branch)
    run("git", "commit", "-q", "-m", f"Nieuwe baan uit #{number}", check.SOURCE.name)
    run("git", "push", "-q", "--force", "origin", branch)
    run("git", "checkout", "-q", "main")
    return branch


def handle(issue):
    number = int(issue["number"])
    data = check.read(check.SOURCE.read_text(encoding="utf-8"))
    courses = data["courses"]
    course = {"id": next_id(courses), **parse(issue["body"] or "")}

    problems = check.check({"courses": [*courses, course]}, courses)
    if problems:
        lines = "\n".join(f"- {code(problem)}" for problem in problems)
        comment(
            number,
            f"Er klopt nog iets niet:\n\n{lines}\n\nPas je aanvraag hierboven aan "
            "met Edit. Daarna kijk ik opnieuw.",
        )
        return

    branch = push(number, {"courses": [*courses, course]})
    link = f"https://github.com/{REPOSITORY}/compare/main...{branch}?" + urlencode(
        {
            "quick_pull": 1,
            "title": f"Nieuwe baan uit #{number}",
            "body": f"Closes #{number}",
        }
    )
    fields = "\n".join(f"| {key} | {code(value)} |" for key, value in course.items())
    doubles = "".join(
        f"- {code(other['name'])}, nummer {other['id']}\n"
        for other in similar(course, courses)
    )
    comment(
        number,
        "Dank je wel, de gegevens zijn compleet. De maker van de app kijkt ernaar.\n\n"
        f"| Veld | Waarde |\n|---|---|\n{fields}\n\n"
        + (f"**Lijkt op een baan die er al is:**\n\n{doubles}\n" if doubles else "")
        + f"Voor de maker: [bekijk de wijziging en keur hem goed]({link}). "
        "Klopt er iets niet, pas dan de aanvraag hierboven aan.",
    )


def main():
    if len(sys.argv) > 1:
        path = f"repos/{REPOSITORY}/issues/{int(sys.argv[1])}"
        issues = [json.loads(run("gh", "api", path))]
    else:
        path = f"repos/{REPOSITORY}/issues?" + urlencode(
            {"labels": LABEL, "state": "open", "per_page": 100}
        )
        issues = json.loads(run("gh", "api", path))

    for issue in issues:
        has_label = any(label["name"] == LABEL for label in issue["labels"])
        if issue["state"] == "open" and has_label and "pull_request" not in issue:
            handle(issue)


if __name__ == "__main__":
    main()
