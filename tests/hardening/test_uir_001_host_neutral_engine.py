"""Catraca lexical ADR-UIR-001. Base inicial: 574a83ea9d17fbd466bf3a75bcd954b2e7258d50."""

import ast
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
    "kordena_fiscal/web/app.py": 7,
    "kordena_fiscal/web/iron_a1_delegation.py": 36,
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


# Contagens por comparação, com caminhos relativos a src/.
NAMESPACE_BASELINE = {
    "kordena_fiscal/application/bling_operations.py": 1,
    "kordena_fiscal/application/bling_orders.py": 1,
    "kordena_fiscal/application/federal_regime_store.py": 1,
    "kordena_fiscal/connectors/bling_canonical.py": 1,
    "kordena_fiscal/persistence/bling_installations.py": 2,
    "kordena_fiscal/persistence/sqlite_core.py": 1,
    "kordena_fiscal/runtime/bling_multi_worker.py": 1,
    "kordena_fiscal/runtime/bling_oauth_routes.py": 1,
    "kordena_fiscal/runtime/bling_preparation.py": 1,
    "kordena_fiscal/runtime/bling_status.py": 1,
    "kordena_fiscal/runtime/production_gsm.py": 1,
    "kordena_fiscal/runtime/production_multi_gsm.py": 1,
    "kordena_fiscal/runtime/sales_governance.py": 1,
    "kordena_fiscal/web/fiscal_intent_recovery.py": 2,
    "kordena_fiscal/web/iron_a1_delegation.py": 3,
}


def _namespace_operand(node: ast.expr) -> bool:
    fields = {"host_namespace", "namespace"}
    if isinstance(node, ast.Name):
        return node.id in fields
    if isinstance(node, ast.Attribute):
        # QName.namespace identifies an XML vocabulary, not a Bridge host.
        if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute):
            if node.value.func.attr == "QName" and node.attr == "namespace":
                return False
        return node.attr in fields or (node.attr == "value" and _namespace_operand(node.value))
    if isinstance(node, ast.Subscript):
        key = node.slice
    elif (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get" and node.args
    ):
        key = node.args[0]
    else:
        return False
    return isinstance(key, ast.Constant) and key.value in fields


def _fixed_operand(node: ast.expr, constants: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.Name):
        return node.id in constants or node.id.isupper()
    if isinstance(node, ast.Attribute):
        return node.attr.isupper()
    if isinstance(node, (ast.Tuple, ast.Set, ast.List)):
        return any(_fixed_operand(item, constants) for item in node.elts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id in {"HostNamespace", "frozenset", "set", "tuple", "list"} and any(
            _fixed_operand(arg, constants) for arg in node.args
        )
    return False


def namespace_comparisons(source: str) -> int:
    module = ast.parse(source)
    constants: set[str] = set()
    for stmt in module.body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None:
            if _fixed_operand(stmt.value, constants):
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                constants.update(target.id for target in targets if isinstance(target, ast.Name))

    total = 0
    for comparison in ast.walk(module):
        if isinstance(comparison, ast.Compare):
            left = comparison.left
            for op, right in zip(comparison.ops, comparison.comparators, strict=True):
                if isinstance(op, (ast.Eq, ast.NotEq, ast.In, ast.NotIn)) and (
                    (_namespace_operand(left) and _fixed_operand(right, constants))
                    or (_fixed_operand(left, constants) and _namespace_operand(right))
                ):
                    total += 1
                left = right
    return total


def test_namespace_comparisons_in_engine() -> None:
    counts = {
        path.relative_to(SRC).as_posix(): namespace_comparisons(path.read_text("utf-8"))
        for path in SRC.rglob("*.py") if not path.is_relative_to(PACKS)
    }
    assert_frozen_counts(counts, NAMESPACE_BASELINE)


@pytest.mark.parametrize(("expr", "expected"), [
    ("host_namespace == 'new-host'", 1),
    ("scope.host_namespace not in ('new-host', another_host)", 1),
    ("namespace.value == NATIVE_HOST", 1),
    ("HOST != row.get('host_namespace')", 1),
    ("record['host_namespace'] == configured_host", 1),
    ("ctx.namespace != HostNamespace('connector')", 1),
    ("ns.host_namespace in settings.HOSTS", 1),
    ("etree.QName(element).namespace != DOCUMENT_TYPES", 0),
    ("left.host_namespace != right.host_namespace", 0),
    ("payload['host_namespace'] != scope.host_namespace", 0),
    ("'host_namespace' in metadata", 0),
])
def test_namespace_comparison_detection(expr: str, expected: int) -> None:
    assert namespace_comparisons("configured_host = 'consumer'\n" + expr) == expected
