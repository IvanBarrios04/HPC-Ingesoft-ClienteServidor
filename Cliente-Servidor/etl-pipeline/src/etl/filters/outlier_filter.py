from etl.core.filter import Filter
from etl.core.record import is_null
from etl.strategies.outlier import STRATEGIES, OutlierStrategy


class OutlierFilter(Filter):
    """Contexto del Strategy: delega la detección en la estrategia inyectada."""
    def __init__(self, column: str, strategy: OutlierStrategy):
        self.column, self.strategy = column, strategy

    def process(self, records):
        idx = [i for i, r in enumerate(records) if not is_null(r.fields.get(self.column))]
        values = [records[i].fields[self.column] for i in idx]
        bad = {idx[j] for j in self.strategy.find_outliers(values)}
        return [r for i, r in enumerate(records) if i not in bad]

    @classmethod
    def from_config(cls, params):
        params = dict(params)
        name = params.pop("strategy")
        if name not in STRATEGIES:
            raise ValueError(f"Estrategia desconocida '{name}'. Opciones: {sorted(STRATEGIES)}")
        return cls(params.pop("column"), STRATEGIES[name](**params))
