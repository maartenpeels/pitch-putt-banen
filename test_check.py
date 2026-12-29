import unittest
from datetime import datetime, timezone

import check


def course(id=1, name="Course", holes=18, **other):
    return {"id": id, "name": name, "holes": holes, "kind": "par3", **other}


def problems(*courses, published=()):
    return check.check({"courses": list(courses)}, published)


class CheckTest(unittest.TestCase):
    def test_the_real_list_is_valid(self):
        data = check.read(check.SOURCE.read_text(encoding="utf-8"))
        self.assertEqual(check.check(data), [])

    def test_optional_fields(self):
        full = course(
            sortName="Course",
            street="Dorpsstraat 1",
            postalCode="1234 AB",
            city="Voorbeeld",
            phone="0123-456789",
            email="info@voorbeeld.nl",
            access="permit",
            closed=True,
            lat=52.1,
            lon=5,
            landscape={"background": "dunes", "water": False},
        )
        self.assertEqual(problems(full), [])

    def test_each_mistake_gives_one_problem(self):
        for mistake in [
            course(id="1"),
            course(id=True),
            course(id=0),
            course(id=100_000),
            course(name=""),
            course(name=" Course"),
            course(name="Course\n::warning::"),
            course(name="B" * 101),
            course(name=None),
            course(holes="18"),
            course(holes=27),
            course(closed="true"),
            course(phone=""),
            course(email="voorbeeld.nl"),
            course(postalCode="1234AB"),
            course(tel="0123-456789"),
            course(kind="golf"),
            {"id": 1, "name": "Course", "holes": 9},
            course(access="free"),
            course(lat=52.1),
            course(lon=5.2),
            course(lat="52.1", lon=5.2),
            course(lat=52.1, lon=True),
            course(lat=52.1, lon=None),
            course(lat=5.2, lon=5.2),
            course(lat=52.1, lon=52.1),
            course(landscape="dunes"),
            course(landscape={"background": "sea"}),
            course(landscape={"water": 0}),
            course(landscape={"water": "true"}),
            course(landscape={"sky": "blue"}),
            "Course",
        ]:
            with self.subTest(mistake):
                self.assertEqual(len(problems(mistake)), 1)

    def test_a_used_number_names_the_next_free_one(self):
        [problem] = problems(course(1, "A"), course(1, "B"), course(7, "C"))
        self.assertIn("id 1 already belongs to A. Use 8.", problem)

    def test_a_name_can_be_used_once(self):
        self.assertEqual(len(problems(course(1, "Course"), course(2, "course"))), 1)

    def test_a_published_course_cannot_disappear(self):
        [problem] = problems(course(1, "A"), published=[course(1, "A"), course(2, "B")])
        self.assertIn("B (id 2) is gone", problem)

    def test_unreadable_files(self):
        for text in ["", "[]", '{"courses": {}}', '{"courses": [{"id": 1,}]}',
                     '{"courses": [{"id": 1, "id": 2}]}']:
            with self.subTest(text), self.assertRaises(check.InvalidList):
                check.read(text)

    def test_the_published_file_has_the_time(self):
        text = check.build({"courses": []}, datetime(2027, 1, 5, 9, tzinfo=timezone.utc))
        self.assertIn('"updated": "2027-01-05T09:00:00Z"', text)


if __name__ == "__main__":
    unittest.main()
