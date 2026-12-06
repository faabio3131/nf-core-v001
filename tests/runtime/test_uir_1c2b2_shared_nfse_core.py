"""Shared NFS-e core: governed planning, pinned policy and legacy parity."""

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest
from test_uir_1c2b1_service_preparation_admission import (
    HML,
    HOST,
    NFSE,
    NOW,
    PREPARE,
    _authorized,
    _case,
    _contents,
    _readiness,
    _registry,
)
from test_uir_1c2b1_service_preparation_admission import (
    database as database,
)

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance import JurisdictionCapabilityError
from kordena_fiscal.control_plane.commercial import (
    ConfiguredFiscalOperation,
    ProviderBinding,
    UnitModuleBinding,
)
from kordena_fiscal.domain import (
    Cpf,
    FiscalValidationError,
    Money,
    SourceReference,
)
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.issuance import NfseServiceTaker
from kordena_fiscal.operations import (
    FiscalOperationKind,
    FiscalOperationSnapshot,
    FiscalOperationTotals,
)
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.runtime.governed_service_nfse import (
    GovernedReference,
    GovernedServiceIntent,
    parse_service_review,
    plan_governed_service_nfse,
)
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.native_sale_policy import sale_policy_key
from kordena_fiscal.runtime.nfse_preparation_core import (
    NfsePreparationMaterial,
    NfseReviewedFacts,
    plan_nfse_preparation,
    validate_nfse_preparation_plan,
)
from kordena_fiscal.runtime.sales_governance import MODULE_ID, GovernedRegistry

KEY = bytes(range(32))
SERVICE = {
    "state_code": "SP",
    "municipality_ibge_code": "3550308",
    "municipal_service_code": "0101",
    "national_taxation_code": "010101",
    "description": "Synthetic service",
    "source_normative": "urn:synthetic:service",
    "rule_version": 1,
    "iss_withheld": False,
}


def _ref(receipt):
    return GovernedReference(receipt["external_id"], receipt["version"], receipt["pin"])


def _approve(reg, kind, external_id, data, validator=None):
    expiry = NOW + timedelta(days=1)
    draft = reg.change(
        kind=kind, external_id=external_id, expected=0, action="propose",
        data=data, actor="synthetic-proposer", evidence=None, expires_at=expiry,
        now=NOW, command="propose-" + external_id, review_validator=validator,
    )
    return _ref(reg.change(
        kind=kind, external_id=external_id, expected=draft["version"], action="approve",
        data=None, actor="synthetic-reviewer", evidence="synthetic-approval",
        expires_at=expiry, now=NOW, command="approve-" + external_id, human=True,
        review_validator=validator,
    ))


@pytest.fixture
def world(database, tmp_path):
    db, filename = database
    packs = _registry()
    authority = _authorized(db, packs)
    scope = authority.scope
    with db() as uow:
        profile = uow.control_plane.resolve_profile(
            host_namespace=HOST.namespace.value, tenant_id=scope.tenant_id,
            unit_id=scope.unit_id, environment=scope.environment, instant=NOW,
        )
        assert profile is not None
        uow.commercial.put_module_binding(UnitModuleBinding(
            scope.tenant_id, scope.unit_id, scope.environment, MODULE_ID,
        ))
        binding = ProviderBinding(
            binding_id="uir-nfse-provider", tenant_id=scope.tenant_id,
            unit_id=scope.unit_id, environment=HML, document_kind=NFSE,
            jurisdiction=profile.address.jurisdiction,
            operation=ConfiguredFiscalOperation.AUTHORIZE,
            provider_id=NACIONAL_HOMOLOGATION_PROVIDER_ID,
        )
        uow.commercial.put_provider_binding(binding)
        selector = {
            "issuer_profile_id": profile.profile_id,
            "issuer_profile_version": profile.version,
            "issuer_cnpj": profile.cnpj.value,
            "issuer_tax_regime": int(profile.tax_regime),
            "issuer_municipality_ibge": profile.address.jurisdiction.municipality_ibge_code,
            "service_state_code": SERVICE["state_code"],
            "service_municipality_ibge": SERVICE["municipality_ibge_code"],
            "national_taxation_code": SERVICE["national_taxation_code"],
            "municipal_service_code": SERVICE["municipal_service_code"],
            "taker_country": "BR",
            "iss_withheld": False,
            "nbs_code": None,
            "municipal_taxation_detail": None,
            "source_normative": SERVICE["source_normative"],
            "rule_version": SERVICE["rule_version"],
        }
        policy = {
            "schema_version": 1, "policy_id": "synthetic-uir-policy", "version": 1,
            "host_namespace": scope.host_namespace, "tenant_id": scope.tenant_id,
            "unit_id": scope.unit_id, "environment": HML.value, "document_kind": NFSE.value,
            "rules": [{
                "rule_id": "ordinary", "selector": selector,
                "treatment": {
                    "iss_taxation_code": "1", "special_regime_code": "0",
                    "normative_reference": "urn:synthetic:ordinary", "rule_version": 1,
                    "effective_from": (NOW.date() - timedelta(days=1)).isoformat(),
                    "effective_to": None, "simples_assessment_code": "1",
                    "result_country_code": None, "immunity_type_code": None,
                    "iss_rate": "3.00",
                },
            }],
        }
        root = tmp_path / "policies"
        root.mkdir()
        name = sale_policy_key(scope, NFSE)
        raw = json.dumps(policy, sort_keys=True).encode()
        digest = hashlib.sha256(raw).hexdigest()
        (root / (name + ".json")).write_bytes(raw)
        (root / (name + ".sha256")).write_text(digest, encoding="ascii")
        reg = GovernedRegistry(uow, scope, HOST.tenant_id, HOST.unit_id, KEY)
        service = _approve(reg, "service", "service-01", SERVICE)
        use_case = _case(FiscalOperationKind.SERVICE)
        review_data = {
            "document_kind": "nfse",
            "service_ref": {
                "external_id": service.external_id, "version": service.version, "pin": service.pin,
            },
            "use_case_id": use_case, "issuer_profile_id": profile.profile_id,
            "issuer_profile_version": profile.version, "policy_id": policy["policy_id"],
            "policy_version": policy["version"], "policy_sha256": digest,
        }
        review = _approve(reg, "review", "review-01", review_data, parse_service_review)
        uow.commit()
    gross = Money(Decimal("147.00"))
    operation = FiscalOperationSnapshot(
        scope=scope, operation_reference=SourceReference("billing-charge", "charge-01"),
        operation_kind=FiscalOperationKind.SERVICE, occurred_at=NOW - timedelta(minutes=5),
        totals=FiscalOperationTotals.from_net_amount(gross),
    )
    intent = GovernedServiceIntent(
        service, review, use_case, operation.occurred_at.date(),
        SERVICE["description"], gross, NfseServiceTaker(
            tax_id=Cpf("52998224725"), legal_name="Synthetic Taker", address=profile.address,
        ),
    )
    return {
        "db": db, "filename": filename, "profile": profile, "binding": binding,
        "packs": packs, "authority": authority, "operation": operation, "intent": intent,
        "policy": policy, "root": root, "name": name, "review_data": review_data,
    }


def _plan(world, **overrides):
    return plan_governed_service_nfse(**({
        "factory": world["db"], "authorized": world["authority"], "packs": world["packs"],
        "readiness": _readiness(PREPARE), "operation": world["operation"],
        "intent": world["intent"], "idempotency_key": "synthetic-command",
        "document_id": "synthetic-planned-document", "registry_key": KEY,
        "now": NOW, "environ": {POLICY_ENV: str(world["root"])},
    } | overrides))


def test_governed_plan_and_reviewed_portal_material_share_canonical_document(world):
    before = _contents(world["filename"])
    plan = _plan(world)
    assert plan.document.totals.iss_amount == Money(Decimal("4.41"))
    assert plan.document.dps_number is None
    assert plan.provider_id == NACIONAL_HOMOLOGATION_PROVIDER_ID
    assert plan.sp4_original_builder is None and plan.sp4_rps_series is None
    d = plan.document
    line = d.services[0]
    portal_material = NfsePreparationMaterial(
        scope=d.scope, issuer=d.issuer, document_id=d.document_id, source=d.source,
        issued_at=d.issued_at, competence_date=d.competence_date, taker=world["intent"].taker,
        taker_reference=d.service_taker_reference,
        facts=NfseReviewedFacts(
            service_jurisdiction=d.service_jurisdiction,
            national_taxation_code=line.national_taxation_code,
            municipal_service_code=line.municipal_service_code, description=line.description,
            gross_amount=line.gross_amount.amount, deduction_amount=line.deduction_amount.amount,
            iss_amount=line.iss_amount.amount, iss_withheld=line.iss_withheld,
            source_normative=line.source_normative, rule_version=line.rule_version,
        ),
    )
    equivalent = plan_nfse_preparation(
        FiscalApplicationService(world["db"]), portal_material, now=NOW,
        environ={POLICY_ENV: str(world["root"])},
    )
    validate_nfse_preparation_plan(equivalent)
    assert equivalent == plan
    assert _contents(world["filename"]) == before


def test_one_approved_review_admits_multiple_charges_and_inline_takers_without_writes(world):
    before = _contents(world["filename"])
    first = _plan(world)
    second_amount = Money(Decimal("0.50"))
    second = _plan(
        world, document_id="synthetic-second",
        operation=replace(
            world["operation"], operation_reference=SourceReference("billing-charge", "charge-02"),
            totals=FiscalOperationTotals.from_net_amount(second_amount),
        ),
        intent=replace(
            world["intent"], gross_amount=second_amount,
            taker=replace(world["intent"].taker, tax_id=Cpf("12345678909"), legal_name="Other"),
        ),
    )
    assert second.document.document_id != first.document.document_id
    assert second.document.service_taker != first.document.service_taker
    assert second.document.totals.iss_amount == Money(Decimal("0.02"))
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("change", ["wrong-pin", "wrong-service", "gross", "description", "foreign",
                                    "future", "historical-profile", "empty-readiness", "no-policy"])
def test_denials_are_read_only(world, change):
    intent, operation = world["intent"], world["operation"]
    kwargs = {}
    if change == "wrong-pin":
        intent = replace(intent, review=replace(intent.review, pin="f" * 64))
    elif change == "wrong-service":
        intent = replace(intent, service=replace(intent.service, external_id="other"))
    elif change == "gross":
        intent = replace(intent, gross_amount=Money(Decimal("148.00")))
    elif change == "description":
        intent = replace(intent, description="Unreviewed")
    elif change == "foreign":
        intent = replace(intent, taker=NfseServiceTaker(
            tax_id=None, nif="synthetic", legal_name="Foreign",
        ))
    elif change == "future":
        intent = replace(intent, competence_date=NOW.date() + timedelta(days=1))
    elif change == "historical-profile":
        intent = replace(intent, competence_date=NOW.date() - timedelta(days=2))
    elif change == "empty-readiness":
        kwargs["readiness"] = _readiness(empty=True)
    elif change == "no-policy":
        kwargs["environ"] = {}
    before = _contents(world["filename"])
    errors = (FiscalValidationError, PersistenceConflictError, JurisdictionCapabilityError)
    with pytest.raises(errors):
        _plan(world, intent=intent, operation=operation, **kwargs)
    assert _contents(world["filename"]) == before


def test_revoked_review_blocks_new_charges(world):
    scope = world["authority"].scope
    ref = world["intent"].review
    with world["db"]() as uow:
        reg = GovernedRegistry(uow, scope, HOST.tenant_id, HOST.unit_id, KEY)
        reg.change(
            kind="review", external_id=ref.external_id, expected=ref.version, action="revoke",
            data=None, actor="synthetic-reviewer", evidence="synthetic-revocation",
            expires_at=NOW + timedelta(hours=1), now=NOW, command="revoke-review", human=True,
        )
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError):
        _plan(world)
    assert _contents(world["filename"]) == before


def test_expired_review_blocks_new_charges(world):
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError):
        _plan(world, now=NOW + timedelta(days=2))
    assert _contents(world["filename"]) == before


def test_governed_non_national_binding_cannot_fall_back(world):
    with world["db"]() as uow:
        uow.commercial.put_provider_binding(replace(
            world["binding"], provider_id="cajamar-geisweb-homologation",
        ))
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="exact National"):
        _plan(world)
    assert _contents(world["filename"]) == before


def _new_policy_and_review(world, change):
    policy = world["policy"]
    treatment = policy["rules"][0]["treatment"]
    if change == "rate-missing":
        treatment.pop("iss_rate")
    elif change == "special":
        treatment["special_regime_code"] = "2"
        treatment.pop("iss_rate")
    elif change == "expired":
        treatment["effective_to"] = NOW.date().isoformat()
    elif change == "ambiguous":
        rule = policy["rules"][0]
        policy["rules"].append(rule | {"rule_id": "duplicate-selector"})
    else:
        raise AssertionError("unexpected test case")
    raw = json.dumps(policy, sort_keys=True).encode()
    digest = hashlib.sha256(raw).hexdigest()
    (world["root"] / (world["name"] + ".json")).write_bytes(raw)
    (world["root"] / (world["name"] + ".sha256")).write_text(digest, encoding="ascii")
    with world["db"]() as uow:
        reg = GovernedRegistry(
            uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY,
        )
        approved = _approve(
            reg, "review", "policy-review", world["review_data"] | {"policy_sha256": digest},
            parse_service_review,
        )
        uow.commit()
    return replace(world["intent"], review=approved)


@pytest.mark.parametrize("change", ["rate-missing", "special", "expired", "ambiguous"])
def test_even_approved_pin_cannot_bypass_ordinary_policy_guards(world, change):
    intent = _new_policy_and_review(world, change)
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError):
        _plan(world, intent=intent)
    assert _contents(world["filename"]) == before


def test_replacement_policy_pin_requires_new_review(world):
    policy = world["policy"]
    policy["version"] = 2
    raw = json.dumps(policy, sort_keys=True).encode()
    digest = hashlib.sha256(raw).hexdigest()
    (world["root"] / (world["name"] + ".json")).write_bytes(raw)
    (world["root"] / (world["name"] + ".sha256")).write_text(digest, encoding="ascii")
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError, match="policy pin"):
        _plan(world)
    assert _contents(world["filename"]) == before


def test_explicit_payment_or_discount_is_not_admitted(world):
    from kordena_fiscal.operations import FiscalOperationPayment

    operation = world["operation"]
    before = _contents(world["filename"])
    for changed in (
        replace(operation, payments=(FiscalOperationPayment("pix", operation.totals.net_amount),)),
        replace(
            operation, totals=replace(
                operation.totals, discount_amount=Money(Decimal("1.00")),
                net_amount=Money(Decimal("146.00")),
            ),
        ),
        replace(operation, settled_at=NOW),
    ):
        with pytest.raises(FiscalValidationError):
            _plan(world, operation=changed)
    assert _contents(world["filename"]) == before
