"""Cliente de la Chain of Responsibility: adapta la cadena de validadores a un Filter."""
from etl.core.filter import Filter
from etl.validators import Validator, build_chain


class ValidationFilter(Filter):
    def __init__(self, chain: Validator, drop: bool = True):
        self.chain, self.drop = chain, drop

    def process(self, records):
        out = []
        for r in records:
            error = self.chain.validate(r)
            if error:
                if self.drop:
                    continue
                r = r.evolve(issue=f"inválido: {error}")
            out.append(r)
        return out

    @classmethod
    def from_config(cls, params):
        return cls(build_chain(params["rules"]), params.get("drop", True))
