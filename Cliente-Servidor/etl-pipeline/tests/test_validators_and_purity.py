import dataclasses
import unittest

import conftest_path  # noqa: F401
from etl.core.record import Record
from etl.filters import (CaseNormalizationFilter, DateNormalizationFilter, NullImputationFilter,
                         NumericCastFilter, TextTrimFilter, ValidationFilter, build_filter)
from etl.validators import build_chain


def recs(*rows):
    return [Record(dict(r)) for r in rows]


class PurityTests(unittest.TestCase):
    """Pipes and Filters: un filtro NO debe alterar la entrada que recibe."""

    def test_record_is_frozen(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            Record({"a": 1}).fields = {}

    def test_filters_do_not_mutate_input(self):
        filters = [TextTrimFilter(), CaseNormalizationFilter(["a"], "upper"),
                   NumericCastFilter(["n"]), NullImputationFilter("n", "mean"),
                   DateNormalizationFilter("d")]
        for f in filters:
            data = recs({"a": " x ", "n": None, "d": "zz"}, {"a": "y", "n": 2.0, "d": "2023-01-01"})
            snapshot = [(dict(r.fields), r.issues) for r in data]
            f.process(data)
            self.assertEqual([(r.fields, r.issues) for r in data], snapshot, type(f).__name__)


class ChainTests(unittest.TestCase):
    RULES = [{"type": "required", "columns": ["id"]},
             {"type": "range", "column": "age", "min": 18, "max": 70},
             {"type": "pattern", "column": "id", "regex": r"\d+"}]

    def test_chain_valid_record_passes_all_links(self):
        self.assertIsNone(build_chain(self.RULES).validate(Record({"id": "7", "age": 30})))

    def test_chain_stops_at_first_failing_link(self):
        msg = build_chain(self.RULES).validate(Record({"id": "", "age": 5}))
        self.assertIn("obligatorio", msg)          # corta en `required`, nunca llega a `range`

    def test_each_link_can_reject(self):
        chain = build_chain(self.RULES)
        self.assertIn("rango", chain.validate(Record({"id": "1", "age": 99})))
        self.assertIn("patrón", chain.validate(Record({"id": "abc", "age": 30})))

    def test_validation_filter_drop_and_flag(self):
        data = recs({"id": "1", "age": 30}, {"id": "2", "age": 99})
        self.assertEqual(len(ValidationFilter(build_chain(self.RULES), drop=True).process(data)), 1)
        flagged = ValidationFilter(build_chain(self.RULES), drop=False).process(data)
        self.assertEqual(len(flagged), 2)
        self.assertTrue(flagged[1].issues and not flagged[0].issues)

    def test_from_config_and_unknown_rule(self):
        f = build_filter({"type": "validate", "params": {"rules": self.RULES}})
        self.assertIsInstance(f, ValidationFilter)
        with self.assertRaises(ValueError):
            build_filter({"type": "validate", "params": {"rules": [{"type": "magia"}]}})


if __name__ == "__main__":
    unittest.main()
