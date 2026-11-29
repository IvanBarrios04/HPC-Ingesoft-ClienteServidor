"""Strategy: algoritmos intercambiables de detección de outliers."""
import statistics
from abc import ABC, abstractmethod


class OutlierStrategy(ABC):
    @abstractmethod
    def find_outliers(self, values: list[float]) -> set[int]:
        """Devuelve los ÍNDICES de los valores atípicos."""


class ZScoreStrategy(OutlierStrategy):
    def __init__(self, threshold: float = 3.0):
        self.threshold = threshold

    def find_outliers(self, values):
        if len(values) < 2:
            return set()
        mean, sd = statistics.mean(values), statistics.pstdev(values)
        if sd == 0:
            return set()
        return {i for i, v in enumerate(values) if abs(v - mean) / sd > self.threshold}


class IQRStrategy(OutlierStrategy):
    def __init__(self, k: float = 1.5):
        self.k = k

    def find_outliers(self, values):
        if len(values) < 4:
            return set()
        q1, _, q3 = statistics.quantiles(values, n=4)
        low, high = q1 - self.k * (q3 - q1), q3 + self.k * (q3 - q1)
        return {i for i, v in enumerate(values) if v < low or v > high}


STRATEGIES: dict[str, type[OutlierStrategy]] = {
    "zscore": ZScoreStrategy,
    "iqr": IQRStrategy,
}
