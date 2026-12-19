"""R1-RTC C5: the timeline's regime and its source label come from the authority used.

Regression for the PR #708 E2E review: the Portal line "Regime: … · fonte: …" must
reflect the declared federal regime only when the reviewed declaration was really
effective for the whole competence, and must say "CRT do perfil" otherwise. The CRT
alone never yields Lucro Presumido or Lucro Real.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from kordena_fiscal.cognitive.federal_benefits_api import build_federal_issuer_verifier
from kordena_fiscal.cognitive.rtc_timeline_api import _regime
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAddress,
    FiscalEnvironment,
    FiscalProfile,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime, FederalRegimeDeclaration

SCOPE = ExecutionScope(
    "tenant-a", "unit-a", FiscalEnvironment.HOMOLOGATION, "c5-regime-source", "fm-nfcore",
)
ISSUER = Cnpj("09107283000140")
MONTH = date(2026, 11, 1)
JAN_2025 = datetime(2025, 1, 1, tzinfo=UTC)
LOADER = "kordena_fiscal.cognitive.federal_benefits_api.load_federal_regime_declarations"
PORTAL = Path(__file__).resolve().parents[2] / "portal" / "app.js"


def _profile(crt: TaxRegimeCode) -> FiscalProfile:
    return FiscalProfile(
        profile_id="issuer", scope=SCOPE, cnpj=ISSUER,
        legal_name="Empresa Sintetica", tax_regime=crt,
        state_registration=StateRegistration("SP", None, exempt=True),
        primary_cnae=CnaeCode("8011101"),
        address=FiscalAddress(
            street="Rua A", number="1", district="Centro", municipality_name="Cajamar",
            jurisdiction=BrazilianJurisdiction("SP", "3509205"), postal_code="07750000",
        ),
        effective_from=JAN_2025,
    )


def _declaration(regime, effective, *, crt=TaxRegimeCode.NORMAL, until=None):
    return FederalRegimeDeclaration(
        scope=SCOPE, crt=crt, federal_income_tax_regime=regime, effective_from=effective,
        effective_to=until, source_reference="ECF sintetica revisada", issuer_cnpj=ISSUER,
    )


class _Uow:
    def __init__(self, profile):
        self.profile = profile
        self.control_plane = self

    def resolve_profile(self, **kwargs):
        return self.profile


def _source(monkeypatch, profile, declarations):
    """Run the C5 regime resolution through the real canonical verifier."""
    monkeypatch.setattr(LOADER, lambda factory, scope: tuple(declarations))
    uow = _Uow(profile)

    @contextmanager
    def factory():
        yield uow

    verify = build_federal_issuer_verifier(factory, SCOPE)
    return _regime(verify, profile, MONTH)


@pytest.mark.parametrize(("regime", "expected"), [
    (FederalIncomeTaxRegime.LUCRO_PRESUMIDO, "LUCRO_PRESUMIDO"),
    (FederalIncomeTaxRegime.LUCRO_REAL, "LUCRO_REAL"),
])
def test_effective_declaration_is_the_source(monkeypatch, regime, expected):
    profile = _profile(TaxRegimeCode.NORMAL)
    assert _source(monkeypatch, profile, [_declaration(regime, JAN_2025)]) == (
        expected, "federal_regime_declaration")


def test_simples_declaration_matching_crt_is_the_source(monkeypatch):
    profile = _profile(TaxRegimeCode.SIMPLES_NACIONAL)
    declaration = _declaration(FederalIncomeTaxRegime.SIMPLES_NACIONAL, JAN_2025,
                               crt=TaxRegimeCode.SIMPLES_NACIONAL)
    assert _source(monkeypatch, profile, [declaration]) == ("SIMPLES", "federal_regime_declaration")


@pytest.mark.parametrize("crt", [TaxRegimeCode.NORMAL, TaxRegimeCode.SIMPLES_NACIONAL])
def test_missing_declaration_falls_back_to_crt_and_never_to_lp_or_lr(monkeypatch, crt):
    regime, source = _source(monkeypatch, _profile(crt), [])
    assert source == "profile_crt"
    assert regime in {"NORMAL", "SIMPLES"}
    assert regime not in {"LUCRO_PRESUMIDO", "LUCRO_REAL"}


def test_future_declaration_is_not_used_for_the_current_competence(monkeypatch):
    future = _declaration(FederalIncomeTaxRegime.LUCRO_PRESUMIDO, datetime(2027, 1, 1, tzinfo=UTC))
    assert _source(monkeypatch, _profile(TaxRegimeCode.NORMAL), [future]) == (
        "NORMAL", "profile_crt")


def test_regime_change_inside_the_competence_is_not_resolved(monkeypatch):
    change = datetime(2026, 11, 15, tzinfo=UTC)
    declarations = [
        _declaration(FederalIncomeTaxRegime.LUCRO_PRESUMIDO, JAN_2025, until=change),
        _declaration(FederalIncomeTaxRegime.LUCRO_REAL, change),
    ]
    assert _source(monkeypatch, _profile(TaxRegimeCode.NORMAL), declarations) == (
        "NORMAL", "profile_crt")


def test_declaration_inconsistent_with_profile_crt_is_not_used(monkeypatch):
    stale = _declaration(FederalIncomeTaxRegime.LUCRO_PRESUMIDO, JAN_2025)
    assert _source(monkeypatch, _profile(TaxRegimeCode.SIMPLES_NACIONAL), [stale]) == (
        "SIMPLES", "profile_crt")


def test_mei_comes_from_the_crt_and_says_so(monkeypatch):
    declaration = _declaration(FederalIncomeTaxRegime.SIMPLES_NACIONAL, JAN_2025,
                               crt=TaxRegimeCode.MEI)
    assert _source(monkeypatch, _profile(TaxRegimeCode.MEI), [declaration]) == (
        "MEI", "profile_crt")


def test_portal_has_a_label_for_every_regime_source_and_regime():
    """The Portal labels exactly the sources and regimes the runner can return."""
    text = PORTAL.read_text(encoding="utf-8")
    sources = re.search(r"const RTC_SOURCE_LABELS = \{(.*?)\};", text, re.S)
    regimes = re.search(r"const RTC_REGIME_LABELS = \{(.*?)\};", text, re.S)
    assert sources and regimes
    assert set(re.findall(r"(\w+):", sources.group(1))) == {
        "federal_regime_declaration", "profile_crt"}
    assert set(re.findall(r"(\w+):", regimes.group(1))) == {
        "SIMPLES", "MEI", "NORMAL", "LUCRO_PRESUMIDO", "LUCRO_REAL"}
    assert '"declaração do regime federal"' in sources.group(1)
