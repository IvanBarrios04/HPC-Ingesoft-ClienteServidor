import xml.etree.ElementTree as ET

from etl.adapters.base import Reader
from etl.adapters.factory import ReaderFactory
from etl.core.record import Record


@ReaderFactory.register(".xml")
class XmlReader(Reader):
    """Cada hijo directo de la raíz es un registro; sus hijos son los campos."""
    def read(self, path):
        root = ET.parse(path).getroot()
        return [Record({c.tag: c.text for c in row}) for row in root]
