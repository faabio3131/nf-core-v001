"""T08 federal-benefit coverage and deterministic, conservative candidate screening.

This is not a second tax engine. No inferred tax rate, tax credit, authorisation,
legal eligibility or automatic fiscal configuration is produced here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime
from kordena_fiscal.tax.rtc_transition import (
    IPI_ZERO_RATE_START,
    LC224_SOURCE,
    LC224_STANDARD_EFFECTS,
    LC224_TIMELINESS_EFFECTS,
    legacy_tax_position,
)

RULE_SCHEMA = "nfcore.federal-benefit-rule/v1"
FACTS_SCHEMA = "nfcore.federal-benefit-facts/v1"
ENGINE_VERSION = "nfcore.federal-benefits/2026-v2-r1-rtc"
_CNAE = re.compile(r"[0-9]{7}\Z")
_NCM = re.compile(r"[0-9]{8}\Z")
_REFERENCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:@+-]{2,127}\Z")


@dataclass(frozen=True, slots=True)
class FederalProgram:
    code: str
    tax_code: str
    legal_act: str
    official_url: str
    operation: str
    minimum_evidence: tuple[str, ...]
    earliest_competence: date
    eligible_regimes: frozenset[FederalIncomeTaxRegime]


_NON_SIMPLES = frozenset({
    FederalIncomeTaxRegime.LUCRO_REAL,
    FederalIncomeTaxRegime.LUCRO_PRESUMIDO,
})
_ALL_INCOME_REGIMES = frozenset(FederalIncomeTaxRegime)


# A source registry is an index to official material, NOT a reviewed rule.
# A named program alone does not establish its current validity or eligibility.
PROGRAMS: dict[str, FederalProgram] = {
    "LEI_DO_BEM": FederalProgram(
        "LEI_DO_BEM", "IRPJ_CSLL", "Lei 11.196/2005, cap. III",
        "https://www.gov.br/mcti/pt-br/acompanhe-o-mcti/lei-do-bem/paginas/legislacao",
        "rd_innovation",
        ("reviewed_rd_project", "reviewed_eligible_expenditure",
         "fiscal_regular_status", "profitability_review"),
        date(2006, 1, 1),
        frozenset({FederalIncomeTaxRegime.LUCRO_REAL}),
    ),
    "REIDI": FederalProgram(
        "REIDI", "PIS_COFINS", "Lei 11.488/2007",
        "https://www.gov.br/pt-br/servicos/habilitar-empresa-no-regime-especial-de-"
        "incentivos-para-o-desenvolvimento-da-infraestrutura-reidi",
        "infrastructure_project",
        ("approved_infrastructure_project", "reidi_habilitation",
         "reviewed_acquisition_link"),
        date(2007, 6, 15),
        _NON_SIMPLES,
    ),
    "IBS_CBS_RURAL": FederalProgram(
        "IBS_CBS_RURAL", "IBS_CBS", "LC 214/2025, arts. 164 e 168",
        "https://www2.camara.leg.br/legin/fed/leicom/2025/"
        "leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.html",
        "rural_purchase",
        ("supplier_non_contributor_status", "regular_ibs_cbs_status",
         "reviewed_purchase", "current_rate_source"),
        date(2027, 1, 1),
        _ALL_INCOME_REGIMES,
    ),
    "IBS_CBS_RECICLAGEM": FederalProgram(
        "IBS_CBS_RECICLAGEM", "IBS_CBS", "LC 214/2025, art. 170",
        "https://www2.camara.leg.br/legin/fed/leicom/2025/"
        "leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.html",
        "recycling_purchase",
        ("eligible_material_classification", "eligible_supplier_status",
         "regular_ibs_cbs_status", "reviewed_purchase", "current_rate_source"),
        date(2027, 1, 1),
        _ALL_INCOME_REGIMES,
    ),
    "RECAP": FederalProgram(
        "RECAP", "PIS_COFINS", "Lei 11.196/2005, arts. 12 a 16",
        "https://www.gov.br/pt-br/servicos/habilitar-empresa-no-recap",
        "export_capital_goods",
        ("recap_habilitation", "export_revenue_review", "capital_acquisition_review",
         "current_regime_conditions"),
        date(2005, 11, 21),
        _NON_SIMPLES,
    ),
    "REINTEGRA": FederalProgram(
        "REINTEGRA", "PIS_COFINS", "Lei 13.043/2014, arts. 21 e seguintes",
        "https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/"
        "restituicao-ressarcimento-reembolso-e-compensacao/creditos/"
        "reintegra/conceito%20e%20prazos",
        "goods_export",
        ("export_document_review", "goods_origin_status",
         "industrialized_in_brazil_review", "tipi_classification_review",
         "imported_inputs_condition", "current_regime_conditions",
         "current_rate_source"),
        date(2014, 11, 13),
        _NON_SIMPLES,
    ),
    "SISPROM": FederalProgram(
        "SISPROM", "IRRF", "Lei 9.481/1997, art. 1º, III, a, com Lei 11.774/2008",
        "https://www.gov.br/pt-br/servicos/informar-operacoes-de-promocoes-"
        "de-produtos-e-servicos-no-exterior-com-reducao-do-ir",
        "export_promotion",
        ("sisprom_registration", "reviewed_foreign_payment",
         "promotion_scope_review", "registration_channel_at_competence_review"),
        date(2008, 9, 18),
        _ALL_INCOME_REGIMES,
    ),
    "IPI_EXPORTADOR": FederalProgram(
        "IPI_EXPORTADOR", "IPI", "Lei 10.637/2002, art. 29, § 1º, II",
        "https://www.gov.br/pt-br/servicos/habilitar-empresa-no-regime-especial-"
        "de-suspensao-do-ipi-imposto-sobre-produtos-industrializados",
        "ipi_export_acquisition",
        ("ipi_contributor_status", "export_revenue_review",
         "ipi_suspension_habilitation", "reviewed_purchase",
         "eligible_material_review", "prior_year_export_share_review"),
        date(2002, 10, 1),
        _NON_SIMPLES,
    ),
}


@dataclass(frozen=True, slots=True)
class ReviewedFederalIssuer:
    """Provided by the existing issuer profile and federal-regime authority."""

    cnpj: str
    cnae: str
    regime: FederalIncomeTaxRegime
    scope_identity: tuple[str, ...]
    # Must come from a separate authoritative IBS/CBS option/status, never CRT.
    ibs_cbs_regular_authorized: bool | None = None


# R1-RTC: what replaces each PIS/Cofins program after ADCT art. 126 (2027).
# Never an automatic migration; a successor named here only opens a human review.
_LC214_URL = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm"
_LC214_SHA256 = "3231d65e25816c6236a304acf3cd97c23c0d5a655166746e943f97179d9985ea"
_DECRETO_12955_URL = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d12955.htm"
_CGIBS_RES6_URL = (
    "https://www.cgibs.gov.br/upload/arquivos/202604/"
    "30084927-res-cgibs-n-6-30-abr-2026-regulamenta-o-ibs.pdf"
)
_PIS_COFINS_AFTER_2026: dict[str, tuple[str, dict[str, Any]]] = {
    "REIDI": ("reidi_pis_cofins_suspension_extinct_successor_review", {
        "legal_act": "LC 214/2025, art. 106",
        "regulation_reference": (
            "Decreto 12.955/2026, art. 187 (CBS); Resolução CGIBS nº 6/2026 (IBS)"
        ),
        "source": _LC214_URL,
        "primary_source_verified": True,
        "primary_source_sha256": _LC214_SHA256,
        "cbs_regulation_source": _DECRETO_12955_URL,
        "regulation_source": _CGIBS_RES6_URL,
        "rtc_cst": "550",
        "rtc_cclasstrib": "550016",
        "automatic_migration": False,
        "status": "review_required",
        "note": (
            "suspensão de IBS/CBS confirmada em fonte primária (LC 214/2025 art. 106; "
            "Decreto 12.955/2026 art. 187; CST 550 / cClassTrib 550016). "
            "Exige habilitação, vínculo com projeto/operação e revisão da condição transitória "
            "do § 4º; sem migração automática"
        ),
    }),
    "RECAP": ("recap_successor_not_established_in_primary_source", {
        "legal_act": (
            "Lei 11.196/2005, arts. 12 a 16 "
            "(revogados expressamente pela LC 214/2025, art. 542, XXXIV, d; "
            "base PIS/Cofins extinta pela EC 132/2023, ADCT art. 126)"
        ),
        "source": _LC214_URL,
        "primary_source_verified": True,
        "primary_source_sha256": _LC214_SHA256,
        "revocation_provision": "LC 214/2025, art. 542, XXXIV, d",
        "automatic_migration": False,
        "status": "not_established",
        "note": (
            "revogação expressa dos arts. 12 a 16 da Lei 11.196/2005 confirmada em fonte "
            "primária (Planalto, 19/12/2026), sem regime sucessor em IBS/CBS — manter fail-closed"
        ),
    }),
    "REINTEGRA": ("reintegra_pis_cofins_credit_basis_extinct", {
        "legal_act": (
            "Lei 13.043/2014, art. 28-A (LC 216/2025, art. 3º); extinção condicionada "
            "à cobrança da CBS e à extinção do PIS/Cofins; revisar saldos anteriores"
        ),
        "source": "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp216.htm#art3",
        "historical_revocation_source": _LC214_URL,
        "historical_revocation_source_verified": True,
        "historical_revocation_source_sha256": _LC214_SHA256,
        "revocation_provision": "LC 214/2025, art. 542, LI, a (Lei 12.546/2011, arts. 1º–3º)",
        "automatic_migration": False,
        "status": "not_established",
        "transition_disposition": "extinct_new_accrual_from_2027_review_transitional_balances",
        "note": (
            "não estender a revogação dos arts. 1º a 3º da Lei 12.546/2011 à Lei "
            "13.043/2014; aplicar o gatilho próprio do art. 28-A e revisar saldos, "
            "sem migração automática"
        ),
    }),
}

# LC 224/2025, art. 4º, § 4º: one mechanism per modality, never a linear discount.
LC224_MODALITIES: dict[str, tuple[str, str]] = {
    "isencao_aliquota_zero": ("I", "exemption_replaced_by_10pct_of_standard_rate"),
    "aliquota_reduzida": ("II", "reduced_rate_90pct_plus_10pct_of_standard_rate"),
    "reducao_base": ("III", "base_reduction_kept_at_90pct_of_specific_law"),
    "credito": ("IV", "credit_use_capped_at_90pct_remainder_cancelled"),
    "reducao_tributo_devido": ("V", "tax_due_reduction_kept_at_90pct"),
    "regime_receita_bruta": ("VI", "gross_revenue_percentage_increased_10pct"),
    "regime_base_presumida": (
        "VII", "presumed_base_percentages_increased_10pct_s5_threshold_review",
    ),
}
# § 8º exceptions I-XIII, plus a reviewed statement that the tax is outside § 1º.
LC224_EXCEPTIONS = frozenset({
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII",
})
LC224_OUT_OF_SCOPE = "fora_do_escopo_art4_s1"
_LC224_EFFECTS = frozenset({
    LC224_STANDARD_EFFECTS.isoformat(), LC224_TIMELINESS_EFFECTS.isoformat(),
})


@dataclass(frozen=True, slots=True)
class Lc224Classification:
    """Reviewed LC 224/2025 framing of one federal benefit; carries no amount."""

    applies: bool
    modality: str | None
    effective_from: date | None
    exception: str | None
    review_reference: str
    competence: date

    def as_json(self) -> dict[str, Any]:
        if self.applies:
            assert self.modality is not None and self.effective_from is not None
            item, mechanism = LC224_MODALITIES[self.modality]
            return {
                "applies": True, "effective": self.competence >= self.effective_from,
                "modality": self.modality,
                "provision": f"LC 224/2025, art. 4º, § 4º, {item}",
                "mechanism": mechanism, "exception": None,
                "review_reference": self.review_reference, "source": LC224_SOURCE,
            }
        provision = (
            "LC 224/2025, art. 4º, § 1º" if self.exception == LC224_OUT_OF_SCOPE
            else f"LC 224/2025, art. 4º, § 8º, {self.exception}"
        )
        return {
            "applies": False, "effective": None, "modality": None,
            "provision": provision, "mechanism": None, "exception": self.exception,
            "review_reference": self.review_reference, "source": LC224_SOURCE,
        }


def decode_lc224(
    payload: object, program: FederalProgram, competence: date,
) -> Lc224Classification | None:
    """Read the reviewed ``lc224`` block of a federal policy; ``None`` if absent.

    The block states the reviewer's legal framing. Nothing here infers which
    modality or which LC 224 art. 14 effective date applies.
    """
    if not isinstance(payload, dict):
        raise FiscalValidationError("unsupported federal benefit policy")
    if "lc224" not in payload:
        return None
    block = payload["lc224"]
    if program.tax_code == "IBS_CBS":
        raise FiscalValidationError("LC 224/2025 art. 4º não alcança benefícios de IBS/CBS")
    if not isinstance(block, dict) or not set(block) <= {
        "applies", "modality", "effective_from", "exception", "review_reference",
    }:
        raise FiscalValidationError("bloco LC 224 inválido")
    applies = block.get("applies")
    reference = block.get("review_reference")
    if type(applies) is not bool or not _reference(reference):
        raise FiscalValidationError("bloco LC 224 exige applies e referência de revisão")
    assert isinstance(reference, str)
    modality = block.get("modality")
    exception = block.get("exception")
    raw_from = block.get("effective_from")
    if applies:
        if modality not in LC224_MODALITIES or exception is not None:
            raise FiscalValidationError(
                "LC 224/2025 exige uma das modalidades do art. 4º, § 4º, sem exceção"
            )
        if raw_from not in _LC224_EFFECTS:
            raise FiscalValidationError(
                "LC 224/2025, art. 14: produção de efeitos deve ser 2026-01-01 ou 2026-04-01"
            )
        assert isinstance(modality, str) and isinstance(raw_from, str)
        return Lc224Classification(True, modality, date.fromisoformat(raw_from), None,
                                   reference, competence)
    if modality is not None or raw_from is not None or (
        exception not in LC224_EXCEPTIONS and exception != LC224_OUT_OF_SCOPE
    ):
        raise FiscalValidationError(
            "LC 224/2025: benefício não alcançado exige exceção do art. 4º, § 8º "
            "(I a XIII) ou fora do § 1º"
        )
    assert isinstance(exception, str)
    return Lc224Classification(False, None, None, exception, reference, competence)


def _reference(value: object) -> bool:
    return isinstance(value, str) and _REFERENCE.fullmatch(value) is not None


def _codes(value: object, pattern: re.Pattern[str], *, allow_empty: bool) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > 1000 or (
        not allow_empty and not value
    ):
        raise FiscalValidationError("invalid reviewed federal classification list")
    if not all(isinstance(v, str) and pattern.fullmatch(v) for v in value):
        raise FiscalValidationError("invalid reviewed federal classification code")
    if len(set(value)) != len(value):
        raise FiscalValidationError("duplicate federal classification code")
    return tuple(value)


def assess_federal_program(
    *, program: FederalProgram, competence: date, issuer: ReviewedFederalIssuer,
    activity_cnae: str, operation_ncm: str | None, operation: str,
    allowed_regimes: tuple[str, ...], cnae_scope: str, allowed_cnaes: tuple[str, ...],
    ncm_scope: str, allowed_ncms: tuple[str, ...],
    required_evidence: tuple[str, ...], evidence: dict[str, str],
    lc224: Lc224Classification | None = None,
) -> dict[str, Any]:
    """Advisory triage of a reviewed rule; never determines legal entitlement.

    Every program's minimum evidence is mandatory even if the reviewed policy
    happens to omit it. An empty allowlist cannot silently mean 'all'.
    R1-RTC: PIS/Cofins programs stop at ADCT art. 126 (2027), each with its own
    reason and successor review; LC 224/2025 framing is required from 2026.
    """
    if competence < program.earliest_competence:
        return _outcome("not_applicable", ("program_not_effective",))
    if program.tax_code == "PIS_COFINS":
        position = legacy_tax_position("PIS_COFINS", competence)
        if position.status == "extinct":
            reason, successor = _PIS_COFINS_AFTER_2026[program.code]
            return _outcome("not_applicable", (position.reason_code, reason),
                            rtc_successor=successor)
    if program.tax_code == "IPI" and competence >= IPI_ZERO_RATE_START:
        # ADCT art. 126, III: IPI at zero from 2027 except ZFM-incentivised
        # products; whether a suspension still matters needs a human review.
        return _outcome("insufficient_basis",
                        ("ipi_zero_rate_from_2027_adct_126_review_required",))
    lc224_json: dict[str, Any] | None = None
    if program.tax_code != "IBS_CBS" and competence >= LC224_STANDARD_EFFECTS:
        if lc224 is None:
            return _outcome("insufficient_basis", ("lc224_classification_required",))
        if lc224.competence != competence:
            raise FiscalValidationError("classificação LC 224 de outra competência")
        lc224_json = lc224.as_json()
    elif lc224 is not None:
        raise FiscalValidationError("classificação LC 224 fora do seu alcance")
    result = _screen(
        program=program, competence=competence, issuer=issuer,
        activity_cnae=activity_cnae, operation_ncm=operation_ncm, operation=operation,
        allowed_regimes=allowed_regimes, cnae_scope=cnae_scope,
        allowed_cnaes=allowed_cnaes, ncm_scope=ncm_scope, allowed_ncms=allowed_ncms,
        required_evidence=required_evidence, evidence=evidence,
    )
    result["lc224"] = lc224_json
    return result


def _screen(
    *, program: FederalProgram, competence: date, issuer: ReviewedFederalIssuer,
    activity_cnae: str, operation_ncm: str | None, operation: str,
    allowed_regimes: tuple[str, ...], cnae_scope: str, allowed_cnaes: tuple[str, ...],
    ncm_scope: str, allowed_ncms: tuple[str, ...],
    required_evidence: tuple[str, ...], evidence: dict[str, str],
) -> dict[str, Any]:
    if issuer.regime not in program.eligible_regimes:
        return _outcome("not_applicable", ("statutory_regime_excluded",))
    if issuer.regime.value not in allowed_regimes:
        return _outcome("not_applicable", ("federal_regime_excluded",))
    if program.tax_code == "IBS_CBS" and issuer.ibs_cbs_regular_authorized is not True:
        return _outcome("insufficient_basis", ("regular_ibs_cbs_authority_missing",))
    if program.code == "LEI_DO_BEM" and (
        issuer.regime is not FederalIncomeTaxRegime.LUCRO_REAL
    ):
        return _outcome("not_applicable", ("lei_do_bem_lucro_real_required",))
    if operation != program.operation:
        return _outcome("not_applicable", ("operation_excluded",))
    if cnae_scope == "allowlist" and activity_cnae not in allowed_cnaes:
        return _outcome("not_applicable", ("cnae_not_covered",))
    if ncm_scope == "allowlist":
        if operation_ncm is None:
            return _outcome("insufficient_basis", ("ncm_not_reviewed",))
        if operation_ncm not in allowed_ncms:
            return _outcome("not_applicable", ("ncm_not_covered",))
    required = (*program.minimum_evidence, *required_evidence)
    missing = sorted({key for key in required if key not in evidence})
    if missing:
        return _outcome("insufficient_basis", tuple("missing:" + key for key in missing))
    return _outcome("potential", ("accountant_review_required",))


def _outcome(
    status: str, reasons: tuple[str, ...], *, rtc_successor: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "status": status, "reason_codes": list(reasons), "engine_version": ENGINE_VERSION,
        "advisory_only": True, "requires_human_approval": True,
        "issuance_authorized": False, "eligibility_certified": False,
        "approved_cents": None, "realized_cents": None,
        "estimated_cents": None, "dirbi_review_required": status == "potential",
        "rtc_successor": None if rtc_successor is None else dict(rtc_successor),
        "lc224": None,
    }


def decode_policy(payload: object) -> tuple[
    FederalProgram, tuple[str, ...], str, tuple[str, ...],
    str, tuple[str, ...], tuple[str, ...],
]:
    if not isinstance(payload, dict) or payload.get("schema_version") != RULE_SCHEMA:
        raise FiscalValidationError("unsupported federal benefit policy")
    if payload.get("review_status") != "reviewed" or not _reference(
        payload.get("review_reference")
    ):
        raise FiscalValidationError("reviewed federal benefit policy required")
    code = payload.get("program_code")
    if not isinstance(code, str):
        raise FiscalValidationError("invalid federal benefit program code")
    program = PROGRAMS.get(code)
    if program is None:
        raise FiscalValidationError("unknown federal benefit program")
    allowed = payload.get("allowed_regimes")
    if not isinstance(allowed, list) or not allowed or not all(
        isinstance(value, str) for value in allowed
    ):
        raise FiscalValidationError("explicit federal regimes required")
    if len(set(allowed)) != len(allowed) or any(
        value not in {item.value for item in FederalIncomeTaxRegime}
        for value in allowed
    ):
        raise FiscalValidationError("invalid reviewed federal regime")
    # Never allow rule metadata to weaken program-specific legal conditions.
    if program.code == "LEI_DO_BEM" and allowed != ["lucro_real"]:
        raise FiscalValidationError("Lei do Bem requires Lucro Real")
    if not set(allowed) <= {regime.value for regime in program.eligible_regimes}:
        raise FiscalValidationError("federal program forbids a policy income-tax regime")
    cnae_scope = payload.get("cnae_scope")
    ncm_scope = payload.get("ncm_scope")
    if cnae_scope not in {"reviewed_any", "allowlist"} or ncm_scope not in {
        "reviewed_any", "allowlist"
    }:
        raise FiscalValidationError("explicit CNAE/NCM coverage required")
    cnaes = _codes(payload.get("allowed_cnaes"), _CNAE, allow_empty=cnae_scope != "allowlist")
    ncms = _codes(payload.get("allowed_ncms"), _NCM, allow_empty=ncm_scope != "allowlist")
    if cnae_scope == "reviewed_any" and cnaes or ncm_scope == "reviewed_any" and ncms:
        raise FiscalValidationError("conflicting reviewed classification coverage")
    required = payload.get("required_evidence")
    if not isinstance(required, list) or len(required) > 32 or not all(
        _reference(item) for item in required
    ) or len(set(required)) != len(required):
        raise FiscalValidationError("invalid mandatory federal evidence")
    if payload.get("operation") != program.operation:
        raise FiscalValidationError("federal benefit operation mismatches official registry")
    return program, tuple(allowed), cnae_scope, cnaes, ncm_scope, ncms, tuple(required)


def decode_facts(payload: object) -> tuple[str, str | None, str, dict[str, str]]:
    if not isinstance(payload, dict) or payload.get("schema_version") != FACTS_SCHEMA:
        raise FiscalValidationError("unsupported federal benefit facts")
    if payload.get("review_status") != "reviewed" or not _reference(
        payload.get("review_reference")
    ):
        raise FiscalValidationError("reviewed federal facts required")
    cnae = payload.get("activity_cnae")
    ncm = payload.get("operation_ncm")
    operation = payload.get("operation")
    if not isinstance(cnae, str) or _CNAE.fullmatch(cnae) is None:
        raise FiscalValidationError("invalid federal activity CNAE")
    if ncm is not None and (not isinstance(ncm, str) or _NCM.fullmatch(ncm) is None):
        raise FiscalValidationError("invalid federal operation NCM")
    if not isinstance(operation, str) or operation not in {
        program.operation for program in PROGRAMS.values()
    }:
        raise FiscalValidationError("unsupported federal operation")
    evidence = payload.get("evidence")
    if not isinstance(evidence, dict) or not 1 <= len(evidence) <= 32 or not all(
        _reference(k) and _reference(v) for k, v in evidence.items()
    ):
        raise FiscalValidationError("reviewed federal evidence references required")
    return cnae, ncm, operation, evidence
