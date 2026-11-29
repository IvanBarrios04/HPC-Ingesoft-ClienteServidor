import json
import tempfile
import unittest
from pathlib import Path

import conftest_path
from etl.adapters import readers, reports, writers  # noqa: F401
from etl.adapters.factory import ReaderFactory, ReportFactory, WriterFactory
from etl.core.builder import PipelineBuilder
from etl.core.config import load_config, validate_config
from etl.core.record import Record
from etl.filters import NullImputationFilter, NumericCastFilter, TextTrimFilter

ROOT = conftest_path.ROOT


class FactoryTests(unittest.TestCase):
    def test_creates_by_extension_case_insensitive(self):
        self.assertEqual(type(ReaderFactory.create("a.CSV")).__name__, "CsvReader")
        self.assertEqual(type(ReaderFactory.create("a.xml")).__name__, "XmlReader")
        self.assertEqual(type(WriterFactory.create("a.json")).__name__, "JsonWriter")
        self.assertEqual(type(ReportFactory.create("a.md")).__name__, "MarkdownReport")

    def test_unknown_extension(self):
        for factory in (ReaderFactory, WriterFactory, ReportFactory):
            with self.assertRaises(ValueError):
                factory.create("datos.xyz")

    def test_registries_are_independent(self):
        self.assertNotIn(".xml", WriterFactory._registry)


class ReaderWriterTests(unittest.TestCase):
    def test_all_readers_give_same_records(self):
        results = []
        for ext in ("csv", "json", "xml"):
            recs = ReaderFactory.create(f"x.{ext}").read(str(ROOT / f"data/sample_dirty.{ext}"))
            self.assertEqual(len(recs), 11, ext)
            results.append(recs[1].fields["name"].strip())
        self.assertEqual(results, ["Luis"] * 3)

    def test_writer_roundtrip(self):
        recs = [Record({"a": 1, "b": "x"}), Record({"a": 2, "b": "y"})]
        with tempfile.TemporaryDirectory() as d:
            WriterFactory.create("o.json").write(recs, f"{d}/o.json")
            WriterFactory.create("o.csv").write(recs, f"{d}/o.csv")
            self.assertEqual(json.loads(Path(f"{d}/o.json").read_text())[1]["b"], "y")
            self.assertEqual(len(ReaderFactory.create("o.csv").read(f"{d}/o.csv")), 2)


class BuilderTests(unittest.TestCase):
    def test_fluent_builder_runs(self):
        with tempfile.TemporaryDirectory() as d:
            report = (PipelineBuilder()
                      .read(str(ROOT / "data/sample_dirty.csv"))
                      .add(TextTrimFilter())
                      .add(NumericCastFilter(["age"]))
                      .add(NullImputationFilter("age", "median"))
                      .write(f"{d}/out.json").build().run())
            self.assertEqual((report.rows_in, report.rows_out), (11, 11))
            self.assertEqual(report.issues, {"age: imputado (median)": 1})

    def test_build_requires_input_and_output(self):
        with self.assertRaises(ValueError):
            PipelineBuilder().read("a.csv").build()

    def test_config_validation(self):
        with self.assertRaises(ValueError):
            validate_config({"input": "a"})
        with self.assertRaises(ValueError):
            validate_config({"input": "a", "output": "b", "filters": [{"params": {}}]})
        with self.assertRaises(ValueError):
            load_config("config.toml")


class EndToEndTests(unittest.TestCase):
    def _run(self, config_name):
        cfg = load_config(str(ROOT / "config" / config_name))
        with tempfile.TemporaryDirectory() as d:
            cfg["input"] = str(ROOT / cfg["input"])
            ext_out, ext_rep = Path(cfg["output"]).suffix, Path(cfg["report"]).suffix
            cfg["output"], cfg["report"] = f"{d}/out{ext_out}", f"{d}/rep{ext_rep}"
            result = PipelineBuilder.from_dict(cfg).run()
            return result, Path(cfg["output"]).read_text(), Path(cfg["report"]).read_text()

    def test_json_config_csv_to_json_with_report(self):
        result, out, rep = self._run("pipeline.example.json")
        self.assertEqual((result.rows_in, result.rows_out), (11, 9))
        rows = json.loads(out)
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r["joined"].startswith("20") for r in rows))
        self.assertNotIn(999999.0, [r["salary"] for r in rows])
        self.assertEqual(json.loads(rep)["rows_out"], 9)
        self.assertEqual(rows[0]["name"], "Ana")

    def test_yaml_config_xml_to_csv_with_markdown_report(self):
        result, out, rep = self._run("pipeline.xml_to_csv.yaml")
        self.assertEqual(result.rows_out, 9)
        self.assertEqual(len(out.strip().splitlines()), 10)  # cabecera + 9
        self.assertIn("## Perfil de columnas", rep)

    def test_same_result_regardless_of_input_format(self):
        outs = []
        for ext in ("csv", "json", "xml"):
            cfg = load_config(str(ROOT / "config/pipeline.example.json"))
            with tempfile.TemporaryDirectory() as d:
                cfg.update(input=str(ROOT / f"data/sample_dirty.{ext}"),
                           output=f"{d}/o.json", report=f"{d}/r.json")
                PipelineBuilder.from_dict(cfg).run()
                outs.append(json.loads(Path(cfg["output"]).read_text()))
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(outs[0], outs[2])


if __name__ == "__main__":
    unittest.main()
