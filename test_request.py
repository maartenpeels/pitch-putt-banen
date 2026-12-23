import unittest

import check
import request

BODY = """### Naam van de baan

Voorbeeldbaan

### Plaats

Voorbeeld

### Aantal holes

9

### Soort baan

Par 3-baan van een golfclub

### Wat heb je nodig om er te spelen?

Baanpermissie

### Website

https://voorbeeld.nl

### Straat en huisnummer

Dorpsstraat 1

### Postcode

1234ab

### Telefoonnummer van de baan

_No response_

### E-mailadres van de baan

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
                "name": "Voorbeeldbaan",
                "holes": 9,
                "kind": "par3",
                "access": "permit",
                "street": "Dorpsstraat 1",
                "postalCode": "1234 AB",
                "city": "Voorbeeld",
            },
        )
        self.assertEqual(check.check({"courses": [{"id": 1, **parsed}]}), [])

    def test_unknown_access_is_left_out(self):
        parsed = request.parse(BODY.replace("Baanpermissie", "Niets, of dat weet ik niet"))
        self.assertNotIn("access", parsed)

    def test_the_form_has_the_same_questions_and_answers(self):
        form = check.SOURCE.with_name(".github") / "ISSUE_TEMPLATE" / "nieuwe-baan.yml"
        text = form.read_text(encoding="utf-8")
        for question in request.QUESTIONS:
            self.assertIn(f"label: {question}\n", text)
        for field in ("kind", "access"):
            for answer in request.ANSWERS[field]:
                self.assertIn(f"- {answer}\n", text)

    def test_other_text_never_passes_the_check(self):
        for body in ["", "Hallo", BODY.replace("Voorbeeldbaan", "Een\nTwee"),
                     BODY.replace("\n9\n", "\n12\n"),
                     BODY.replace("Par 3-baan van een golfclub", "Minigolf")]:
            with self.subTest(body):
                self.assertTrue(check.check({"courses": [{"id": 1, **request.parse(body)}]}))

    def test_the_next_number_and_courses_that_look_the_same(self):
        courses = [
            course(3, "De Voorbeeldbaan"),
            course(1, "Anders", postalCode="1234 AB"),
            course(2, "Texel"),
        ]
        self.assertEqual(request.next_id(courses), 4)
        found = request.similar(request.parse(BODY), courses)
        self.assertEqual([c["id"] for c in found], [3, 1])

    def test_text_in_a_comment_stays_text(self):
        self.assertEqual(request.code("`@iemand`\n# kop"), "`@iemand # kop`")


if __name__ == "__main__":
    unittest.main()
