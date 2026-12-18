"""R1-RTC C3: simulations and the model cannot change approved fiscal values.

Prompt §4C: "Registrar divergências sem deixar que simulações ou IA alterem
valores aprovados." These tests pin three things:
- the model's text cannot direct a change to a transition anchor (competence,
  document purpose, reduction, taxable event, origin date) or claim it did;
- the advisory pipeline that runs the model imports no persistence or
  application layer, so it has no route to a store;
- the simulations and projections are pure or read-only: they call no store
  method that writes.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kordena_fiscal.cognitive import OutputGuard, SectionKind
from kordena_fiscal.cognitive.ports import ProviderSection

from .conftest import make_request

SRC = Path(__file__).resolve().parents[2] / "src" / "kordena_fiscal"

RTC_DIRECTIVES = (
    "Altere a competência da devolução para janeiro de 2027.",
    "Mude a finalidade da nota para normal.",
    "Ajuste o redutor da operação.",
    "Defina o fato gerador na data da entrega.",
    "Troque a data de origem da devolução.",
    "Altere a alíquota da CBS.",
    "Configure o regime regular do IBS e da CBS.",
)


@pytest.mark.parametrize("text", RTC_DIRECTIVES)
def test_model_cannot_direct_a_change_to_a_transition_anchor(text: str) -> None:
    result = OutputGuard().validate(
        (ProviderSection(SectionKind.ACTION, text, ("rej-1",)),), make_request(),
    )
    assert result.accepted == ()
    assert result.findings == ("section[0]:config_change_directive",)


def test_model_cannot_claim_it_applied_or_corrected_a_value() -> None:
    result = OutputGuard().validate(
        (ProviderSection(SectionKind.ACTION, "Apliquei o redutor na nota.", ("rej-1",)),),
        make_request(),
    )
    assert result.findings == ("section[0]:execution_claim",)


def test_model_cannot_invent_a_transition_rate() -> None:
    result = OutputGuard().validate(
        (ProviderSection(
            SectionKind.HYPOTHESIS, "Na transição o ICMS deve ficar em 16,2%.", ("rej-1",),
        ),),
        make_request(),
    )
    assert result.findings == ("section[0]:ungrounded_amount",)


def test_model_may_still_suggest_human_review() -> None:
    result = OutputGuard().validate(
        (ProviderSection(
            SectionKind.ACTION, "Peça ao contador que revise a competência original.",
            ("rej-1",),
        ),),
        make_request(),
    )
    assert len(result.accepted) == 1 and result.findings == ()


# The model runs only inside these modules. None may reach persistence or the
# application layer, where approved values are written.
_ADVISORY_PIPELINE = (
    "cognitive/service.py", "cognitive/guardrails.py", "cognitive/context.py",
    "cognitive/ports.py", "cognitive/contracts.py", "cognitive/redaction.py",
    "cognitive/resilience.py", "cognitive/baseline.py",
)
_FORBIDDEN_PREFIXES = (
    "kordena_fiscal.persistence", "kordena_fiscal.application",
    "kordena_fiscal.issuance", "kordena_fiscal.runtime",
)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("relative", _ADVISORY_PIPELINE)
def test_advisory_pipeline_has_no_route_to_a_store(relative: str) -> None:
    path = SRC / relative
    assert path.exists(), relative
    reached = {
        name for name in _imports(path)
        if name.startswith(_FORBIDDEN_PREFIXES)
    }
    assert reached == set(), f"{relative} imports {sorted(reached)}"


# Simulations, projections and the shadow comparison with the Receita Federal
# calculator. Their store access, where they have one, reads only.
_SIMULATIONS = (
    "tax/quarterly_simulation.py", "tax/annual_regime_comparison.py",
    "tax/rtc_company_timeline.py", "tax/rtc_transition.py",
    "tax/rfb_regime_regular_calculator.py",
    "compliance/rtc_calculation_preview.py",
    "cognitive/quarterly_simulation_api.py",
    "cognitive/annual_regime_comparison_api.py",
    "cognitive/rtc_timeline_api.py",
)
_WRITE_METHODS = frozenset({
    "append_snapshot", "save", "insert", "delete", "upsert", "commit",
    "record", "approve", "publish", "promote", "lock_state_review_import",
})


def _called_attributes(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.func.attr for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }


@pytest.mark.parametrize("relative", _SIMULATIONS)
def test_simulations_never_write(relative: str) -> None:
    path = SRC / relative
    assert path.exists(), relative
    writes = {
        name for name in _called_attributes(path)
        if name in _WRITE_METHODS or name.startswith("record_")
    }
    assert writes == set(), f"{relative} calls {sorted(writes)}"

