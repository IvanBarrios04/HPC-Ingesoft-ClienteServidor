import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import conftest_path  # noqa: F401
from etl.adapters.fanout import FanOutReport, FanOutWriter
from etl.core.metrics import RunReport
from etl.core.record import Record

try:
    from etl.web.app import create_app
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

ROOT = conftest_path.ROOT


class FanOutTests(unittest.TestCase):
    def test_fanout_writes_every_format(self):
        with tempfile.TemporaryDirectory() as d:
            FanOutWriter([".csv", ".json"]).write([Record({"a": 1})], f"{d}/resultado")
            FanOutReport([".json", ".md"]).write(RunReport("s", "t", 1, 1, 0.1), f"{d}/reporte")
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()),
                             ["reporte.json", "reporte.md", "resultado.csv", "resultado.json"])

    def test_fanout_unknown_extension_fails_early(self):
        with self.assertRaises(ValueError):
            FanOutWriter([".parquet"])


@unittest.skipUnless(HAS_FLASK, "Flask no instalado")
class WebTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.client = create_app(jobs_dir=self._tmp.name).test_client()

    def tearDown(self):
        self._tmp.cleanup()

    def get(self, url):
        r = self.client.get(url)
        r.get_data()
        r.close()          # libera el archivo servido (evita ResourceWarning)
        return r

    def upload(self, name, content, **form):
        return self.client.post("/process", content_type="multipart/form-data",
                                data={"file": (io.BytesIO(content), name), **form})

    def sample(self, ext):
        return (ROOT / "data" / f"sample_dirty{ext}").read_bytes()

    def job_links(self, html):
        import re
        return re.findall(r'/jobs/[0-9a-f]{32}/[\w.]+', html)

    def test_index_loads(self):
        r = self.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(".csv", r.get_data(as_text=True))

    def test_all_three_input_formats_produce_same_rows_and_all_downloads(self):
        rows = set()
        for ext in (".csv", ".json", ".xml"):
            r = self.upload(f"datos{ext}", self.sample(ext), mode="auto")
            self.assertEqual(r.status_code, 200, ext)
            html = r.get_data(as_text=True)
            links = self.job_links(html)
            self.assertEqual(len(links), 5)
            for link in links:
                d = self.get(link)
                self.assertEqual(d.status_code, 200, link)
                self.assertIn("attachment", d.headers["Content-Disposition"])
            data = json.loads(self.get(next(l for l in links if l.endswith("resultado.json"))).data)
            rows.add(len(data))
        self.assertEqual(len(rows), 1)  # mismo resultado sin importar el formato de entrada

    def test_custom_config_applies_filters(self):
        cfg = json.loads((ROOT / "config" / "pipeline.example.json").read_text())["filters"]
        r = self.upload("v.csv", self.sample(".csv"), mode="custom", config=json.dumps(cfg))
        links = self.job_links(r.get_data(as_text=True))
        data = json.loads(self.get(next(l for l in links if l.endswith("resultado.json"))).data)
        self.assertEqual(len(data), 9)  # 11 -> 9 con la limpieza completa de ejemplo

    def test_zip_contains_all_outputs(self):
        links = self.job_links(self.upload("v.csv", self.sample(".csv")).get_data(as_text=True))
        z = zipfile.ZipFile(io.BytesIO(self.get(next(l for l in links if l.endswith(".zip"))).data))
        self.assertEqual(sorted(z.namelist()),
                         ["reporte.json", "reporte.md", "resultado.csv", "resultado.json"])

    def test_rejects_bad_input(self):
        cases = {
            "extensión no soportada": self.upload("x.exe", b"abc"),
            "archivo vacío": self.upload("x.csv", b""),
            "sin archivo": self.client.post("/process", data={}),
            "JSON inválido": self.upload("x.csv", b"a\n1\n", mode="custom", config="{no"),
            "filtro desconocido": self.upload("x.csv", b"a\n1\n", mode="custom",
                                              config='[{"type":"magia"}]'),
            "falta parámetro": self.upload("x.csv", b"a\n1\n", mode="custom",
                                           config='[{"type":"case"}]'),
            "no es UTF-8": self.upload("x.csv", "a\nñ\n".encode("latin-1")),
            "XML roto": self.upload("x.xml", b"<root><a>"),
        }
        for label, resp in cases.items():
            self.assertEqual(resp.status_code, 400, label)
            self.assertIn("error", resp.get_data(as_text=True), label)

    def test_failed_job_leaves_no_directory(self):
        self.upload("x.csv", b"")
        self.assertEqual(list(Path(self._tmp.name).iterdir()), [])

    def test_download_is_safe(self):
        links = self.job_links(self.upload("v.csv", self.sample(".csv")).get_data(as_text=True))
        job = links[0].split("/")[2]
        for bad in (f"/jobs/{job}/entrada.csv",          # archivo no publicado
                    f"/jobs/{job}/..%2f..%2fetc%2fpasswd",
                    "/jobs/../resultado.csv", "/jobs/xyz/resultado.csv",
                    f"/jobs/{'0' * 32}/resultado.csv"):  # trabajo inexistente
            self.assertEqual(self.get(bad).status_code, 404, bad)

    def test_output_is_html_escaped(self):
        r = self.upload("v.csv", b"name\n<script>alert(1)</script>\n")
        self.assertNotIn("<script>alert(1)</script>", r.get_data(as_text=True))

    def test_static_assets_are_served(self):
        for path in ("/static/app.css", "/static/app.js",
                     "/static/fonts/bricolage-grotesque.woff2", "/static/fonts/ibm-plex-sans.woff2"):
            self.assertEqual(self.get(path).status_code, 200, path)

    def test_result_page_shows_pipeline_flow_and_descriptions(self):
        html = self.upload("v.csv", self.sample(".csv"), mode="auto").get_data(as_text=True)
        self.assertIn('class="flow"', html)
        self.assertIn("TextTrimFilter", html)
        self.assertIn("Datos limpios en CSV", html)

    def test_header_only_file_does_not_crash_result_page(self):
        r = self.upload("v.csv", b"a,b\n", mode="auto")   # 0 filas: la barra no debe dividir por cero
        self.assertEqual(r.status_code, 200)
        self.assertIn("0 de 0 filas", r.get_data(as_text=True))

    def test_error_page_keeps_user_config(self):
        r = self.upload("x.csv", b"a\n1\n", mode="custom", config="{no")
        html = r.get_data(as_text=True)
        self.assertIn("No se pudo limpiar el archivo", html)
        self.assertIn("{no", html)  # no pierde lo que el usuario escribió

    def test_sample_download_only_allows_samples(self):
        self.assertEqual(self.get("/samples/sample_dirty.csv").status_code, 200)
        self.assertEqual(self.get("/samples/pipeline.example.json").status_code, 404)


if __name__ == "__main__":
    unittest.main()
