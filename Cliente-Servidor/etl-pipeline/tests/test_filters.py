import unittest

import conftest_path  # noqa: F401
from etl.core.record import Record
from etl.filters import (CaseNormalizationFilter, CompositeFilter, DateNormalizationFilter,
                         DropNullsFilter, DuplicateRemovalFilter, NullImputationFilter,
                         NumericCastFilter, OutlierFilter, TextTrimFilter, build_filter)
from etl.strategies.outlier import IQRStrategy, ZScoreStrategy


def recs(*rows):
    return [Record(dict(r)) for r in rows]


class FilterTests(unittest.TestCase):
    def test_trim(self):
        out = TextTrimFilter().process(recs({"a": "  hola "}))
        self.assertEqual(out[0].fields["a"], "hola")

    def test_case(self):
        out = CaseNormalizationFilter(["a"], "upper").process(recs({"a": "ana"}))
        self.assertEqual(out[0].fields["a"], "ANA")
        with self.assertRaises(ValueError):
            CaseNormalizationFilter(["a"], "raro")

    def test_numeric_cast_registers_issue(self):
        out = NumericCastFilter(["x"]).process(recs({"x": "3"}, {"x": "abc"}, {"x": ""}))
        self.assertEqual(out[0].fields["x"], 3.0)
        self.assertIsNone(out[1].fields["x"])
        self.assertTrue(out[1].issues)
        self.assertIsNone(out[2].fields["x"])

    def test_imputation_methods(self):
        for method, expected in [("mean", 2.0), ("median", 1.0), ("mode", 1.0)]:
            data = NumericCastFilter(["x"]).process(recs({"x": "1"}, {"x": "1"}, {"x": ""}, {"x": "4"}))
            out = NullImputationFilter("x", method).process(data)
            self.assertEqual(out[2].fields["x"], expected, method)
        with self.assertRaises(ValueError):
            NullImputationFilter("x", "inventado")

    def test_dates_multiple_formats_and_invalid(self):
        out = DateNormalizationFilter("d").process(
            recs({"d": "2023-01-05"}, {"d": "05/02/2023"}, {"d": "March 3, 2023"}, {"d": "xx"}))
        self.assertEqual([r.fields["d"] for r in out],
                         ["2023-01-05", "2023-02-05", "2023-03-03", None])
        self.assertTrue(out[3].issues)

    def test_drop_nulls(self):
        out = DropNullsFilter(["a"]).process(recs({"a": "1"}, {"a": ""}, {"a": None}, {"a": "N/A"}))
        self.assertEqual(len(out), 1)

    def test_dedup_by_keys_and_full_row(self):
        self.assertEqual(len(DuplicateRemovalFilter(["id"]).process(
            recs({"id": 1, "v": 1}, {"id": 1, "v": 2}))), 1)
        self.assertEqual(len(DuplicateRemovalFilter().process(
            recs({"id": 1, "v": 1}, {"id": 1, "v": 2}))), 2)

    def test_outlier_filter_with_both_strategies(self):
        data = lambda: recs(*[{"v": float(x)} for x in [10, 11, 12, 10, 11, 12, 10, 11, 1000]])
        self.assertEqual(len(OutlierFilter("v", IQRStrategy()).process(data())), 8)
        self.assertEqual(len(OutlierFilter("v", ZScoreStrategy(2.5)).process(data())), 8)

    def test_outlier_ignores_nulls(self):
        out = OutlierFilter("v", IQRStrategy()).process(recs({"v": None}, {"v": 1.0}))
        self.assertEqual(len(out), 2)

    def test_composite_is_a_filter_and_runs_children_in_order(self):
        group = CompositeFilter([TextTrimFilter(), CaseNormalizationFilter(["a"], "upper")], "txt")
        out = group.process(recs({"a": "  ana "}))
        self.assertEqual(out[0].fields["a"], "ANA")
        self.assertEqual(group.label, "Group[txt]")

    def test_nested_composite_from_config(self):
        f = build_filter({"type": "group", "params": {"filters": [
            {"type": "trim"},
            {"type": "group", "params": {"filters": [{"type": "case", "params": {"columns": ["a"], "mode": "upper"}}]}},
        ]}})
        self.assertEqual(f.process(recs({"a": " x "}))[0].fields["a"], "X")

    def test_unknown_filter_and_strategy(self):
        with self.assertRaises(ValueError):
            build_filter({"type": "no_existe"})
        with self.assertRaises(ValueError):
            build_filter({"type": "outliers", "params": {"column": "v", "strategy": "magia"}})


class StrategyTests(unittest.TestCase):
    def test_zscore_constant_values(self):
        self.assertEqual(ZScoreStrategy().find_outliers([5, 5, 5]), set())

    def test_short_inputs(self):
        self.assertEqual(IQRStrategy().find_outliers([1, 2]), set())
        self.assertEqual(ZScoreStrategy().find_outliers([1]), set())


if __name__ == "__main__":
    unittest.main()
