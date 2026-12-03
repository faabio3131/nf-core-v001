"""Catraca lexical ADR-UIR-001. Base inicial: 574a83ea9d17fbd466bf3a75bcd954b2e7258d50."""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
PACKS = SRC / "kordena_fiscal" / "contract_packs"

# Um namespace entre aspas conta uma vez, inclusive para um novo consumidor.
# Em snake_case, "_" separa palavras; dentro de "environment", "iron" não começa uma.
PRODUCT_NAME = re.compile(
    r"""(?P<quote>['"])fm\.[a-z0-9]+(?:[-_][a-z0-9]+)*(?P=quote)"""
    r"|vendedor[-_]?ia|atendevendeia|campaia"
    r"|(?<![^\W_])iron(?=[_\s-]|$)",
    re.IGNORECASE | re.MULTILINE,
)

# Chaves relativas a src/. Remova a chave quando o saldo chegar a zero.
BASELINE = {
    "kordena_fiscal/persistence/iron_a1_delegation.py": 17,
    "kordena_fiscal/persistence/postgres.py": 16,
    "kordena_fiscal/product/command_operational_usage_snapshot_api.py": 1,
    "kordena_fiscal/runtime/api.py": 3,
    "kordena_fiscal/runtime/fiscal_runtime.py": 2,
    "kordena_fiscal/runtime/governed_sales_bridge.py": 2,
    "kordena_fiscal/runtime/sales_preparation.py": 1,
    "kordena_fiscal/security/s2s.py": 1,
    "kordena_fiscal/web/app.py": 7,
    "kordena_fiscal/web/iron_a1_delegation.py": 36,
    "kordena_fiscal/web/native_sale_preparation.py": 1,
}


def assert_frozen_counts(counts: dict[str, int], baseline: dict[str, int]) -> None:
    violations = []
    for path in sorted(counts.keys() | baseline.keys()):
        current = counts.get(path, 0)
        allowed = baseline.get(path, 0)
        if current > allowed:
            message = f"ADR-UIR-001: nome de SaaS no motor ({allowed} -> {current})"
            violations.append(f"{path}: {message}")
        elif current < allowed:
            violations.append(f"{path}: dívida reduzida: atualize a baseline para {current}")
    assert not violations, "\n".join(violations)


def test_host_neutral_engine() -> None:
    counts = {
        path.relative_to(SRC).as_posix(): len(PRODUCT_NAME.findall(path.read_text("utf-8")))
        for path in SRC.rglob("*.py")
        if not path.is_relative_to(PACKS)
    }
    assert_frozen_counts(counts, BASELINE)


@pytest.mark.parametrize(
    "source",
    [
        "'fm.vendedor-ia'", '"fm.iron"', '"fm.kordena"', "'fm.campaia'", "'fm.novo-saas'",
        "VendedorIA", "VENDEDOR_IA", "vendedor-ia", "AtendeVendeIA", "CAMPAIA",
        "IRON_A1", "nfcore_iron_a1", "iron-fit", "IRON A1", "iron",
    ],
)
def test_product_name_occurrence(source: str) -> None:
    assert len(PRODUCT_NAME.findall(source)) == 1


@pytest.mark.parametrize(
    "source", ["environment", "ENVIRONMENT_ID", "environ", "ironic", "kordena", "kordena_fiscal"]
)
def test_unrelated_words(source: str) -> None:
    assert not PRODUCT_NAME.search(source)


def test_new_file_is_rejected_in_memory() -> None:
    source = """if host in ("fm.novo-saas", 'fm.vendedor-ia'): pass"""
    counts = {"synthetic.py": len(PRODUCT_NAME.findall(source))}
    assert counts["synthetic.py"] == 2
    with pytest.raises(AssertionError, match="ADR-UIR-001: nome de SaaS no motor"):
        assert_frozen_counts(counts, {})


def test_existing_file_cannot_grow() -> None:
    with pytest.raises(AssertionError, match="ADR-UIR-001: nome de SaaS no motor"):
        assert_frozen_counts({"existing.py": 2}, {"existing.py": 1})


@pytest.mark.parametrize("actual, expected", [({"legacy.py": 1}, 1), ({}, 0)])
def test_reduction_requires_a_lower_baseline(actual: dict[str, int], expected: int) -> None:
    message = f"dívida reduzida: atualize a baseline para {expected}"
    with pytest.raises(AssertionError, match=message):
        assert_frozen_counts(actual, {"legacy.py": 2})
