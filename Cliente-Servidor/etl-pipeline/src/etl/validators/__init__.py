from etl.validators.base import Validator
from etl.validators.rules import PatternValidator, RangeValidator, RequiredValidator

# Registro: agregar una regla nueva = una clase + una línea aquí (OCP).
VALIDATOR_REGISTRY: dict[str, type[Validator]] = {
    "required": RequiredValidator,
    "range": RangeValidator,
    "pattern": PatternValidator,
}


def build_chain(rules: list[dict]) -> Validator:
    """Enlaza las reglas en cadena: r1 -> r2 -> ... -> rN. Devuelve el primer eslabón."""
    if not rules:
        raise ValueError("'rules' no puede estar vacío")
    links = []
    for rule in rules:
        params = dict(rule)
        kind = params.pop("type", None)
        if kind not in VALIDATOR_REGISTRY:
            raise ValueError(f"Regla desconocida '{kind}'. Disponibles: {sorted(VALIDATOR_REGISTRY)}")
        links.append(VALIDATOR_REGISTRY[kind](**params))
    for current, nxt in zip(links, links[1:]):
        current.set_next(nxt)
    return links[0]
