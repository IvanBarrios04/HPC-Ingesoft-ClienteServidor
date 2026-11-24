"""Pruebas de arquitectura: verifican por código las reglas de Pipes and Filters."""
import ast
import unittest
from pathlib import Path

import conftest_path

SRC = conftest_path.ROOT / "src" / "etl"
CONCRETE_IO = ("etl.adapters.readers", "etl.adapters.writers", "etl.adapters.reports")


def imports_of(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{a.name}" for a in node.names}
    return found


class ArchitectureRules(unittest.TestCase):
    def test_engine_does_not_know_concrete_filters_or_formats(self):
        imps = imports_of(SRC / "core/pipeline.py")
        forbidden = ("etl.filters", "etl.strategies", *CONCRETE_IO)
        bad = [i for i in imps if i.startswith(forbidden)]
        self.assertEqual(bad, [], f"El motor depende de concretos: {bad}")

    def test_filters_do_not_touch_io_or_engine(self):
        for f in (SRC / "filters").glob("*.py"):
            bad = [i for i in imports_of(f)
                   if i.startswith(("etl.adapters", "etl.core.pipeline", "etl.core.builder"))]
            self.assertEqual(bad, [], f"{f.name} viola el aislamiento: {bad}")

    def test_filters_do_not_depend_on_each_other_except_composite(self):
        for f in (SRC / "filters").glob("*.py"):
            if f.name in ("__init__.py", "composite.py"):
                continue
            bad = [i for i in imports_of(f) if i.startswith("etl.filters")]
            self.assertEqual(bad, [], f"{f.name} acopla filtros entre sí: {bad}")

    def test_core_does_not_depend_on_filters_or_concrete_adapters(self):
        for f in (SRC / "core").glob("*.py"):
            if f.name == "builder.py":  # raíz de composición: único lugar permitido
                continue
            bad = [i for i in imports_of(f) if i.startswith(("etl.filters", *CONCRETE_IO))]
            self.assertEqual(bad, [], f"core/{f.name} depende de concretos: {bad}")

    def test_no_extension_or_filter_type_conditionals_in_engine(self):
        src = (SRC / "core/pipeline.py").read_text(encoding="utf-8")
        for token in (".csv", ".json", ".xml", "isinstance", "== \"trim\""):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
