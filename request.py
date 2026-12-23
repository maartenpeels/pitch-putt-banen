"""Turns a request (an issue) into a change that is ready on a branch.

python3 request.py 12    request 12
python3 request.py       all open requests, again on top of main

Anyone can open an issue, so its text cannot be trusted: it never goes to a
shell, and only gets into the file if check.py accepts it.
"""

import difflib
import json
import re
import subprocess
import sys
from urllib.parse import urlencode

import check

REPOSITORY = "maartenpeels/pitch-putt-banen"
LABEL = "new course"
# Invisible in the comment, to find and update it later.
MARKER = "<!-- request -->"
BOT = "github-actions[bot]"

QUESTIONS = {
    "Name of the course": "name",
    "Number of holes": "holes",
    "Kind of course": "kind",
    "What do you need to play there?": "access",
    "Street and number": "street",
    "Postal code": "postalCode",
    "Town": "city",
    "Phone number of the course": "phone",
    "Email address of the course": "email",
}
ANSWERS = {
    "holes": {"9": 9, "18": 18},
    "kind": {
        "Pitch & putt": "pitch-putt",
        "Short golf": "shortgolf",
        "Par 3 course of a golf club": "par3",
    },
    "access": {
        "Nothing, or I don't know": None,
        "Course permit (baanpermissie)": "permit",
        "Handicap 54": "handicap",
    },
}


def parse(body):
    """The fields that were filled in, in the order of QUESTIONS."""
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
    """Courses that may be the same one, for a person to look at."""
    name = course["name"].lower()
    return [
        other
        for other in courses
        if other.get("postalCode", "") == course.get("postalCode")
        or difflib.SequenceMatcher(None, name, other["name"].lower()).ratio() > 0.75
    ]


def code(text):
    """As code, so that a name cannot become a link, an image or a @mention."""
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
    branch = f"course/issue-{number}"
    check.SOURCE.write_text(check.to_text(data), encoding="utf-8")
    run("git", "checkout", "-q", "-B", branch)
    run("git", "commit", "-q", "-m", f"New course from #{number}", check.SOURCE.name)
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
            f"Something is not right yet:\n\n{lines}\n\nPlease edit your request above. "
            "It is then checked again.",
        )
        return

    branch = push(number, {"courses": [*courses, course]})
    link = f"https://github.com/{REPOSITORY}/compare/main...{branch}?" + urlencode(
        {
            "quick_pull": 1,
            "title": f"New course from #{number}",
            "body": f"Closes #{number}",
        }
    )
    fields = "\n".join(f"| {key} | {code(value)} |" for key, value in course.items())
    doubles = "".join(
        f"- {code(other['name'])}, id {other['id']}\n"
        for other in similar(course, courses)
    )
    comment(
        number,
        "Thank you, the details are complete. The maker of the app will take a look.\n\n"
        f"| Field | Value |\n|---|---|\n{fields}\n\n"
        + (f"**Looks like a course that is already there:**\n\n{doubles}\n" if doubles else "")
        + f"For the maker: [review and approve the change]({link}). "
        "To correct something, edit the request above.",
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
