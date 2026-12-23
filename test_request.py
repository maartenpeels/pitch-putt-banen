import unittest

import check
import request

BODY = """### Name of the course

Example Course

### Town

Example

### Number of holes

9

### Kind of course

Par 3 course of a golf club

### What do you need to play there?

Course permit (baanpermissie)

### Website

https://example.com

### Street and number

Dorpsstraat 1

### Postal code

1234ab

### Phone number of the course

_No response_

### Email address of the course

_No response_
"""


def course(id, name, **other):
    return {"id": id, "name": name, "holes": 9, "kind": "par3", **other}


class RequestTest(unittest.TestCase):
    def test_reads_the_form(self):
        parsed = request.parse(BODY.replace("\n", "\r\n"))
        self.assertEqual(
            parsed,
            {
                "name": "Example Course",
                "holes": 9,
                "kind": "par3",
                "access": "permit",
                "street": "Dorpsstraat 1",
                "postalCode": "1234 AB",
                "city": "Example",
            },
        )
        self.assertEqual(check.check({"courses": [{"id": 1, **parsed}]}), [])

    def test_unknown_access_is_left_out(self):
        parsed = request.parse(BODY.replace("Course permit (baanpermissie)", "Nothing, or I don't know"))
        self.assertNotIn("access", parsed)

    def test_the_form_has_the_same_questions_and_answers(self):
        form = check.SOURCE.with_name(".github") / "ISSUE_TEMPLATE" / "new-course.yml"
        text = form.read_text(encoding="utf-8")
        for question in request.QUESTIONS:
            self.assertIn(f"label: {question}\n", text)
        for field in ("kind", "access"):
            for answer in request.ANSWERS[field]:
                self.assertIn(f"- {answer}\n", text)

    def test_other_text_never_passes_the_check(self):
        for body in ["", "Hello", BODY.replace("Example Course", "One\nTwo"),
                     BODY.replace("\n9\n", "\n12\n"),
                     BODY.replace("Par 3 course of a golf club", "Miniature golf")]:
            with self.subTest(body):
                self.assertTrue(check.check({"courses": [{"id": 1, **request.parse(body)}]}))

    def test_the_next_number_and_courses_that_look_the_same(self):
        courses = [
            course(3, "The Example Course"),
            course(1, "Other", postalCode="1234 AB"),
            course(2, "Texel"),
        ]
        self.assertEqual(request.next_id(courses), 4)
        found = request.similar(request.parse(BODY), courses)
        self.assertEqual([c["id"] for c in found], [3, 1])

    def test_text_in_a_comment_stays_text(self):
        self.assertEqual(request.code("`@someone`\n# title"), "`@someone # title`")


if __name__ == "__main__":
    unittest.main()
