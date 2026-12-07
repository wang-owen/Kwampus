import unittest
from datetime import datetime

from santa import assign_pairs, parse_timezone, split_message


class AssignPairsTest(unittest.TestCase):
    def test_everyone_gives_and_receives_once(self):
        for n in range(2, 20):
            santas = list(range(n))
            pairs = assign_pairs(santas)
            givers = [giver for giver, _ in pairs]
            receivers = [receiver for _, receiver in pairs]
            self.assertCountEqual(givers, santas)
            self.assertCountEqual(receivers, santas)

    def test_nobody_gives_to_themselves(self):
        for n in range(2, 20):
            for _ in range(50):
                for giver, receiver in assign_pairs(list(range(n))):
                    self.assertNotEqual(giver, receiver)

    def test_input_is_not_modified(self):
        santas = list(range(10))
        assign_pairs(santas)
        self.assertEqual(santas, list(range(10)))

    def test_empty(self):
        self.assertEqual(assign_pairs([]), [])


class SplitMessageTest(unittest.TestCase):
    def test_short_lines_fit_in_one_message(self):
        self.assertEqual(split_message(["a", "b", "c"]), ["a\nb\nc"])

    def test_splits_at_limit_without_breaking_lines(self):
        lines = [f"line {i:03}" for i in range(500)]
        messages = split_message(lines, limit=100)
        self.assertGreater(len(messages), 1)
        for message in messages:
            self.assertLessEqual(len(message), 100)
        self.assertEqual("\n".join(messages), "\n".join(lines))

    def test_exact_fit(self):
        self.assertEqual(split_message(["aaaa", "bbbb"], limit=9), ["aaaa\nbbbb"])
        self.assertEqual(split_message(["aaaa", "bbbb"], limit=8), ["aaaa", "bbbb"])

    def test_empty(self):
        self.assertEqual(split_message([]), [])


class ParseTimezoneTest(unittest.TestCase):
    def test_alias_is_case_insensitive(self):
        self.assertEqual(parse_timezone("et").key, "America/New_York")
        self.assertEqual(parse_timezone("PT").key, "America/Los_Angeles")

    def test_alias_follows_daylight_saving(self):
        tz = parse_timezone("EST")
        self.assertEqual(datetime(2026, 12, 24, 18, tzinfo=tz).tzname(), "EST")
        self.assertEqual(datetime(2027, 7, 4, 18, tzinfo=tz).tzname(), "EDT")

    def test_iana_name(self):
        self.assertEqual(parse_timezone("Europe/London").key, "Europe/London")

    def test_invalid(self):
        for name in ["XYZ", "", "America", "America/", "../../etc/passwd"]:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    parse_timezone(name)
