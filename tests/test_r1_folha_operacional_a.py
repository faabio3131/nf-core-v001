"""R1-FOLHA-053 (bloco A): FGTS truncation, IRRF minimum and the next-year loader.

Sources: MOS S-1.3 (cons. NO 13/2026), S-5003 item 1.13 ("truncamento após a segunda
casa decimal"); Lei 9.430/1996 art. 67 (dispensa de retenção "igual ou inferior a
R$ 10,00"). Synthetic data only.
"""

import dataclasses
import json
from datetime import date

import pytest

from kordena_fiscal.tax.monthly_payroll import Person, fgts_due, withholding
from kordena_fiscal.tax.payroll_parameters import (
    OFFICIAL,
    ParametersUnavailable,
    parse_published,
    select,
)
from kordena_fiscal.tax.quarterly_simulation import percentage

P2026 = select(date(2026, 1, 1))


def test_fgts_truncates_after_the_second_decimal():
    # 1.000,07 x 8% = 80,0056 -> 80,00 (half up would give 80,01).
    assert fgts_due(100007, 800) == 8000
    assert percentage(100007, 800) == 8001
    # Apprentice 2%: 1.234,99 x 2% = 24,6998 -> 24,69.
    assert fgts_due(123499, 200) == 2469
    with pytest.raises(ValueError):
        fgts_due(-1, 800)


def test_irrf_ten_reais_or_less_is_not_withheld():
    # A single 100% band makes the tax equal to the base, so the limit is exact.
    params = dataclasses.replace(
        P2026,
        version="SYNTHETIC-IRRF-MIN",
        synthetic=True,
        reduction=None,
        irrf_bands=((-1, 10000, 0),),
    )
    person = Person(worker="w", revision=1, dependents=0, prior_social_base=0)
    at_limit = withholding(params.simplified_deduction + 1000, 0, person, params)
    above = withholding(params.simplified_deduction + 1001, 0, person, params)
    # Lei 9.430/1996 art. 67: R$ 10,00 exactly is dispensed; R$ 10,01 is withheld.
    assert (at_limit["tax"], at_limit["irrf"]) == (1000, 0)
    assert (above["tax"], above["irrf"]) == (1001, 1001)


def test_2027_fails_closed_until_the_dou_version_exists():
    assert not any(p.covers(date(2027, 1, 1)) for p in OFFICIAL)
    with pytest.raises(ParametersUnavailable):
        select(date(2027, 1, 1))


def published(**changes):
    """A well-formed document. The numbers are the 2026 ones, used here only to
    exercise the parser; no 2027 value is invented or registered."""
    doc = dict(
        version="BR-2099.01",
        valid_from="2099-01-01",
        valid_until="2099-12-31",
        inss_bands=[list(b) for b in P2026.inss_bands],
        irrf_bands=[list(b) for b in P2026.irrf_bands],
        dependent_deduction=P2026.dependent_deduction,
        simplified_deduction=P2026.simplified_deduction,
        reduction=dict(
            full_until=500000,
            full_amount=31289,
            constant=97862,
            factor="133145/1000000",
            zero_from=735000,
        ),
        minimum_wage=P2026.minimum_wage,
        family_quota=P2026.family_quota,
        family_limit=P2026.family_limit,
        sources=[
            dict(
                rule="INSS",
                norm="Portaria Interministerial (teste)",
                url="https://www.in.gov.br/web/dou/-/portaria-teste",
                published="2099-01-10",
                retrieved="2099-01-11",
            ),
            dict(
                rule="IRRF",
                norm="Lei (teste)",
                url="https://www.gov.br/receitafederal/pt-br/assuntos/tabelas/2099",
                published="2099-01",
                retrieved="2099-01-11",
            ),
        ],
    )
    doc.update(changes)
    return json.dumps(doc).encode()


def test_loader_accepts_a_dou_transcription_and_select_uses_it():
    params = parse_published(published())
    assert params.version == "BR-2099.01" and not params.synthetic
    assert params.notes[0].startswith("published:")
    assert select(date(2099, 5, 1), registry=OFFICIAL + (params,)) is params


@pytest.mark.parametrize(
    "change",
    [
        dict(version="SYNTHETIC-2099"),
        dict(minimum_wage=0),
        dict(dependent_deduction=189.59),
        dict(
            sources=[
                dict(
                    rule="IRRF",
                    norm="x",
                    url="https://www.gov.br/receitafederal/x",
                    published="2099",
                    retrieved="2099",
                )
            ]
        ),
        dict(
            sources=[
                dict(
                    rule="INSS",
                    norm="x",
                    url="https://blog.example.com/tabela",
                    published="2099",
                    retrieved="2099",
                )
            ]
        ),
        dict(valid_from="2099-01-02"),
        dict(irrf_bands=[[466468, 2750, 90873]]),
        dict(extra="field"),
    ],
)
def test_loader_fails_closed(change):
    with pytest.raises(ValueError):
        parse_published(published(**change))


def test_loader_refuses_overlap_with_the_official_registry():
    from kordena_fiscal.tax.payroll_parameters import _validate_registry

    overlapping = parse_published(published(valid_from="2026-06-01", valid_until="2027-05-31"))
    with pytest.raises(ValueError, match="overlapping"):
        _validate_registry(OFFICIAL + (overlapping,))
