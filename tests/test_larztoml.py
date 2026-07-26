"""larztoml test suite — pure stdlib unittest, zero dependencies."""

import unittest
from datetime import date, datetime, timezone

from larztoml import dumps, loads


class TestScalars(unittest.TestCase):
    def test_types(self):
        d = loads('s = "hi"\nn = 42\nf = 3.14\nb = true\nc = false')
        self.assertEqual(d, {"s": "hi", "n": 42, "f": 3.14, "b": True, "c": False})

    def test_number_formats(self):
        d = loads("a = 1_000\nb = 0xff\nc = 0o17\ne = 0b101\ng = 1e3")
        self.assertEqual(d["a"], 1000)
        self.assertEqual(d["b"], 255)
        self.assertEqual(d["c"], 15)
        self.assertEqual(d["e"], 5)
        self.assertEqual(d["g"], 1000.0)

    def test_literal_string(self):
        self.assertEqual(loads("p = 'C:\\\\path'"), {"p": "C:\\\\path"})

    def test_basic_escapes(self):
        self.assertEqual(loads('s = "a\\tb\\nc"'), {"s": "a\tb\nc"})


class TestTables(unittest.TestCase):
    def test_table(self):
        d = loads('[server]\nhost = "localhost"\nport = 8080')
        self.assertEqual(d, {"server": {"host": "localhost", "port": 8080}})

    def test_nested_table(self):
        d = loads('[a.b.c]\nx = 1')
        self.assertEqual(d, {"a": {"b": {"c": {"x": 1}}}})

    def test_array_of_tables(self):
        d = loads('[[user]]\nname = "Ada"\n[[user]]\nname = "Bo"')
        self.assertEqual(d, {"user": [{"name": "Ada"}, {"name": "Bo"}]})

    def test_dotted_key(self):
        d = loads('a.b = 1\na.c = 2')
        self.assertEqual(d, {"a": {"b": 1, "c": 2}})


class TestArraysInline(unittest.TestCase):
    def test_array(self):
        self.assertEqual(loads("x = [1, 2, 3]"), {"x": [1, 2, 3]})

    def test_string_array(self):
        self.assertEqual(loads('x = ["a", "b"]'), {"x": ["a", "b"]})

    def test_multiline_array(self):
        d = loads("x = [\n  1,\n  2,\n  3,\n]")
        self.assertEqual(d, {"x": [1, 2, 3]})

    def test_inline_table(self):
        d = loads('point = {x = 1, y = 2}')
        self.assertEqual(d, {"point": {"x": 1, "y": 2}})

    def test_nested_array(self):
        self.assertEqual(loads("x = [[1, 2], [3, 4]]"), {"x": [[1, 2], [3, 4]]})


class TestDatesComments(unittest.TestCase):
    def test_date(self):
        self.assertEqual(loads("d = 2026-07-27"), {"d": date(2026, 7, 27)})

    def test_datetime_utc(self):
        d = loads("t = 2026-07-27T10:30:00Z")
        self.assertEqual(d["t"], datetime(2026, 7, 27, 10, 30, 0, tzinfo=timezone.utc))

    def test_comments(self):
        d = loads('# header\nx = 1  # inline\ny = 2')
        self.assertEqual(d, {"x": 1, "y": 2})

    def test_hash_in_string(self):
        self.assertEqual(loads('x = "a#b"'), {"x": "a#b"})


class TestDump(unittest.TestCase):
    def test_roundtrip_scalars(self):
        obj = {"title": "app", "port": 8080, "ratio": 0.5, "on": True}
        self.assertEqual(loads(dumps(obj)), obj)

    def test_roundtrip_table(self):
        obj = {"server": {"host": "localhost", "port": 8080},
               "tags": ["a", "b"]}
        self.assertEqual(loads(dumps(obj)), obj)

    def test_roundtrip_array_of_tables(self):
        obj = {"user": [{"name": "Ada"}, {"name": "Bo"}]}
        self.assertEqual(loads(dumps(obj)), obj)

    def test_roundtrip_inline(self):
        obj = {"point": {"x": 1, "y": 2}}
        self.assertEqual(loads(dumps(obj)), obj)


if __name__ == "__main__":
    unittest.main()
