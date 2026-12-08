"""Shared NFS-e core: governed planning, pinned policy and legacy parity."""

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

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
from kordena_fiscal.compliance import (
    CapabilityReadinessService,
    FiscalCapabilityLevel,
    JurisdictionCapabilityError,
    JurisdictionCapabilityMatrix,
    JurisdictionCapabilityRule,
    TechnicalValidationMode,
)
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.control_plane.commercial import (
    ConfiguredFiscalOperation,
    ProviderBinding,
    UnitModuleBinding,
)
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    Cpf,
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalUnitId,
    FiscalValidationError,
    HostNamespace,
    HostScope,
    Money,
    SourceReference,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.issuance import NfseAuthorizationRequest, NfseServiceTaker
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
    NfseReviewedPolicyPin,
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


def _approve(reg, kind, external_id, data, validator=None, *, expiry=None):
    expiry = expiry or NOW + timedelta(days=1)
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
    return _make_world(database, tmp_path)


def _make_world(database, tmp_path, *, jurisdiction=None, tax_regime=None,
                module_enabled=True, service_data=None, service_expiry=None):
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
        if jurisdiction is not None or tax_regime is not None:
            address = (
                replace(profile.address, jurisdiction=jurisdiction)
                if jurisdiction is not None else profile.address
            )
            successor = replace(
                profile, version=profile.version + 1, address=address,
                state_registration=StateRegistration(address.jurisdiction.state_code, exempt=True),
                tax_regime=tax_regime or profile.tax_regime,
                effective_from=NOW - timedelta(hours=6),
            )
            profile = uow.control_plane.supersede_profile(profile, successor)
        if module_enabled is not None:
            uow.commercial.put_module_binding(UnitModuleBinding(
                scope.tenant_id, scope.unit_id, scope.environment, MODULE_ID,
                enabled=module_enabled,
            ))
        service_data = SERVICE if service_data is None else service_data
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
            "service_state_code": service_data["state_code"],
            "service_municipality_ibge": service_data["municipality_ibge_code"],
            "national_taxation_code": service_data["national_taxation_code"],
            "municipal_service_code": service_data["municipal_service_code"],
            "taker_country": "BR",
            "iss_withheld": service_data["iss_withheld"],
            "nbs_code": None,
            "municipal_taxation_detail": None,
            "source_normative": service_data["source_normative"],
            "rule_version": service_data["rule_version"],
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
                    "effective_from": (
                        NOW.astimezone(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
                    ).isoformat(),
                    "effective_to": None,
                    "simples_assessment_code": (
                        "1" if profile.tax_regime is TaxRegimeCode.SIMPLES_NACIONAL else None
                    ),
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
        service = _approve(
            reg, "service", "service-01", service_data, expiry=service_expiry,
        )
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
        service, review, use_case,
        operation.occurred_at.astimezone(ZoneInfo("America/Sao_Paulo")).date(),
        service_data["description"], gross, NfseServiceTaker(
            tax_id=Cpf("52998224725"), legal_name="Synthetic Taker", address=profile.address,
        ),
    )
    return {
        "db": db, "filename": filename, "profile": profile, "binding": binding,
        "packs": packs, "authority": authority, "operation": operation, "intent": intent,
        "policy": policy, "root": root, "name": name, "review_data": review_data,
        "readiness": CapabilityReadinessService(JurisdictionCapabilityMatrix((
            JurisdictionCapabilityRule(
                rule_id="synthetic-nfse-preparation", version=1,
                state_code=profile.address.jurisdiction.state_code,
                municipality_ibge_code=profile.address.jurisdiction.municipality_ibge_code,
                document_kind=NFSE, environment=HML,
                capability_level=FiscalCapabilityLevel.HOMOLOGATION_READY,
                validation_mode=TechnicalValidationMode.STRICT_REJECTION,
                effective_from=NOW - timedelta(days=1),
                source_normative="synthetic:test-only", capabilities=frozenset({PREPARE}),
            ),
        ))),
    }


def _plan(world, **overrides):
    return plan_governed_service_nfse(**({
        "factory": world["db"], "authorized": world["authority"], "packs": world["packs"],
        "readiness": world["readiness"], "operation": world["operation"],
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
    assert (
        NfseAuthorizationRequest.build(equivalent.document).request_fingerprint
        == NfseAuthorizationRequest.build(plan.document).request_fingerprint
    )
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
    elif change == "midnight":
        treatment["effective_to"] = (NOW.date() + timedelta(days=1)).isoformat()
    elif change == "benefit":
        treatment["municipal_benefit_id"] = "35503080000001"
    elif change in {"immune", "export", "non-incidence"}:
        treatment.pop("iss_rate")
        treatment["iss_taxation_code"] = {
            "immune": "2", "export": "3", "non-incidence": "4",
        }[change]
        if change == "immune":
            treatment["immunity_type_code"] = "1"
        if change == "export":
            treatment["result_country_code"] = "US"
    elif change == "deduction":
        evidence = b"synthetic documentary deduction evidence"
        evidence_digest = hashlib.sha256(evidence).hexdigest()
        evidence_root = world["root"] / (world["name"] + ".evidence")
        evidence_root.mkdir()
        (evidence_root / (evidence_digest + ".bin")).write_bytes(evidence)
        treatment.update({
            "deduction_source_type": "billing-charge", "deduction_source_id": "charge-01",
            "deduction_documents": [{
                "kind": "nfse", "access_key": "1" * 50, "legacy_code": "1", "nt009_code": "2",
                "issued_on": NOW.date().isoformat(), "document_total_amount": "10.00",
                "eligible_amount": "10.00", "applied_amount": "1.00",
                "evidence_sha256": evidence_digest, "description": None,
            }],
        })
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


@pytest.mark.parametrize("change", [
    "rate-missing", "special", "expired", "ambiguous", "benefit", "deduction",
    "immune", "export", "non-incidence",
])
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

@pytest.mark.parametrize("representation", ["147", "147.0", "147.00", "147.000", "1.47E+2"])
def test_governed_cents_and_fingerprint_are_canonical(world, representation):
    before = _contents(world["filename"])
    canonical = _plan(world)
    value = Money(Decimal(representation))
    planned = _plan(
        world,
        operation=replace(world["operation"], totals=FiscalOperationTotals.from_net_amount(value)),
        intent=replace(world["intent"], gross_amount=value),
    )
    assert str(planned.document.services[0].gross_amount.amount) == "147.00"
    assert (
        NfseAuthorizationRequest.build(planned.document).request_fingerprint
        == NfseAuthorizationRequest.build(canonical.document).request_fingerprint
    )
    d = canonical.document
    line = d.services[0]
    material = NfsePreparationMaterial(
        scope=d.scope, issuer=d.issuer, document_id=d.document_id, source=d.source,
        issued_at=d.issued_at, competence_date=d.competence_date, taker=world["intent"].taker,
        taker_reference=d.service_taker_reference,
        facts=NfseReviewedFacts(
            d.service_jurisdiction, line.national_taxation_code, line.municipal_service_code,
            line.description, value.amount, Decimal("0"), None, False,
            line.source_normative, line.rule_version,
        ),
    )
    policy = canonical.policy
    assert policy is not None
    direct = plan_nfse_preparation(
        FiscalApplicationService(world["db"]), material, now=NOW,
        required_policy=NfseReviewedPolicyPin(policy.policy_id, policy.version, policy.digest),
        environ={POLICY_ENV: str(world["root"])},
    )
    assert (
        NfseAuthorizationRequest.build(direct.document).request_fingerprint
        == NfseAuthorizationRequest.build(canonical.document).request_fingerprint
    )
    assert _contents(world["filename"]) == before


def test_fractional_cent_rejected_without_rounding(world):
    value = Money(Decimal("147.001"))
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="exact cents"):
        _plan(
            world,
            operation=replace(
                world["operation"], totals=FiscalOperationTotals.from_net_amount(value),
            ),
            intent=replace(world["intent"], gross_amount=value),
        )
    assert _contents(world["filename"]) == before


def test_round_half_up_not_half_even(world):
    amount = Money(Decimal("1.50"))
    before = _contents(world["filename"])
    plan = _plan(
        world, operation=replace(
            world["operation"], totals=FiscalOperationTotals.from_net_amount(amount),
        ), intent=replace(world["intent"], gross_amount=amount),
    )
    assert plan.document.totals.iss_amount == Money(Decimal("0.05"))
    assert _contents(world["filename"]) == before


def test_same_physical_instant_across_utc_brt_has_same_approval_and_fingerprint(world):
    intent = _new_policy_and_review(world, "midnight")
    civil = ZoneInfo("America/Sao_Paulo")
    now = datetime(2026, 12, 4, 22, tzinfo=civil)
    operation = replace(world["operation"], occurred_at=now - timedelta(minutes=5))
    before = _contents(world["filename"])
    a = _plan(world, operation=operation, intent=intent, now=now)
    b = _plan(world, operation=operation, intent=intent, now=now.astimezone(UTC))
    assert a == b
    assert (
        NfseAuthorizationRequest.build(a.document).request_fingerprint
        == NfseAuthorizationRequest.build(b.document).request_fingerprint
    )
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("offset", [UTC, timezone(timedelta(hours=14))])
@pytest.mark.parametrize("now_utc", [False, True])
def test_caller_offset_cannot_advance_brazilian_competence(world, offset, now_utc):
    civil = ZoneInfo("America/Sao_Paulo")
    now = datetime(2026, 12, 4, 22, tzinfo=civil)
    occurrence = (now - timedelta(minutes=5)).astimezone(offset)
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="competence"):
        _plan(
            world, operation=replace(world["operation"], occurred_at=occurrence),
            intent=replace(world["intent"], competence_date=occurrence.date()),
            now=now.astimezone(UTC) if now_utc else now,
        )
    assert _contents(world["filename"]) == before


def test_naive_and_malformed_internal_arguments_fail_closed(world):
    before = _contents(world["filename"])
    for kwargs in (
        {"now": NOW.replace(tzinfo=None)}, {"operation": {}}, {"intent": {}},
    ):
        with pytest.raises(FiscalValidationError):
            _plan(world, **kwargs)
    for raw in (None, [], "review", 123):
        with pytest.raises(FiscalValidationError):
            parse_service_review(raw)
    with pytest.raises(FiscalValidationError):
        replace(world["intent"], service={})
    for identity in (" padded ", "", "a" * 64):
        with pytest.raises(FiscalValidationError):
            NfseReviewedPolicyPin(identity, 1, "a" * 64)
    assert _contents(world["filename"]) == before


def test_review_identity_accepts_canonical_pack_and_profile_vocabulary(world):
    review = parse_service_review(world["review_data"] | {
        "use_case_id": "billing.recurring-service", "issuer_profile_id": "issuer:unit.v1",
    })
    assert review.use_case_id == "billing.recurring-service"
    assert review.issuer_profile_id == "issuer:unit.v1"


def test_valid_other_use_case_cannot_reuse_review(world):
    before = _contents(world["filename"])
    kind = FiscalOperationKind.SUBSCRIPTION
    with pytest.raises(PersistenceConflictError, match="use case"):
        _plan(
            world, operation=replace(world["operation"], operation_kind=kind),
            intent=replace(world["intent"], use_case_id=_case(kind)),
        )
    assert _contents(world["filename"]) == before


def test_non_service_review_shape_cannot_authorize_service(world, monkeypatch):
    from kordena_fiscal.runtime.governed_sale_review import review_material

    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    snapshot_id = "e" * 64
    with world["db"]() as uow:
        reg = GovernedRegistry(
            uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY,
        )
        recipient = _approve(reg, "recipient", "legacy-recipient", {
            "document": "52998224725", "name": "Synthetic Person",
            "street": "Rua Sintetica", "number": "1", "district": "Centro",
            "municipality_name": "Sao Paulo", "municipality_ibge_code": "3550308",
            "state": "SP", "postal_code": "01001000", "ie_indicator": 9,
            "final_consumer": True,
        })
        data = {
            "source": {
                "tenant_id": HOST.tenant_id, "unit_id": HOST.unit_id,
                "snapshot_id": snapshot_id, "fingerprint": "c" * 64,
                "amount_minor": 14700, "currency": "BRL",
            },
            "document_kind": "nfse", "issued_at": world["operation"].occurred_at.isoformat(),
            "jurisdiction": {"state_code": "SP", "municipality_ibge_code": "3550308"},
            "policy_sha256": world["review_data"]["policy_sha256"],
            "recipient_ref": {
                "external_id": recipient.external_id, "version": recipient.version,
                "pin": recipient.pin,
            },
            "lines": [{"ref": world["review_data"]["service_ref"], "gross_amount": "147.00"}],
            "payments": [], "change_amount": "0.00",
        }

        def legacy_validator(raw):
            classified = review_material(reg, snapshot_id, raw, now=NOW)
            assert classified["classification_only"] is True

        ref = _approve(reg, "review", snapshot_id, data, legacy_validator)
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="Reusable NFS-e service review"):
        _plan(world, intent=replace(world["intent"], review=ref))
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("action", ["revoke", "propose", "approve-new-version"])
def test_service_revision_change_blocks_still_approved_review(world, action):
    ref = world["intent"].service
    with world["db"]() as uow:
        reg = GovernedRegistry(uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY)
        action_to_write = "propose" if action == "approve-new-version" else action
        receipt = reg.change(
            kind="service", external_id=ref.external_id, expected=ref.version,
            action=action_to_write, data=SERVICE if action_to_write == "propose" else None,
            actor="synthetic-proposer",
            evidence="synthetic-service-decision" if action == "revoke" else None,
            expires_at=NOW + timedelta(hours=1), now=NOW, command="change-service", human=True,
        )
        if action == "approve-new-version":
            reg.change(
                kind="service", external_id=ref.external_id, expected=receipt["version"],
                action="approve", data=None, actor="synthetic-reviewer",
                evidence="synthetic-new-service-version",
                expires_at=NOW + timedelta(hours=1), now=NOW,
                command="approve-new-service", human=True,
            )
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError, match="approval unavailable"):
        _plan(world)
    assert _contents(world["filename"]) == before


def test_service_expiration_blocks_while_review_still_valid(database, tmp_path):
    world = _make_world(database, tmp_path, service_expiry=NOW + timedelta(minutes=1))
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError, match="approval unavailable"):
        _plan(world, now=NOW + timedelta(minutes=2))
    assert _contents(world["filename"]) == before


def test_real_profile_supersession_invalidates_old_review(world):
    old = world["profile"]
    new = replace(old, version=old.version + 1, effective_from=NOW + timedelta(minutes=1))
    with world["db"]() as uow:
        uow.control_plane.supersede_profile(old, new)
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(PersistenceConflictError, match="Current scoped issuer"):
        _plan(world, now=NOW + timedelta(minutes=2))
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("enabled", [None, False])
def test_governance_module_absent_or_disabled(database, tmp_path, enabled):
    world = _make_world(database, tmp_path, module_enabled=enabled)
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="governance module unavailable"):
        _plan(world)
    assert _contents(world["filename"]) == before


def test_reviewed_withholding_is_outside_governed_slice(database, tmp_path):
    world = _make_world(database, tmp_path, service_data=SERVICE | {"iss_withheld": True})
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="Commercial service facts"):
        _plan(world)
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize(("state", "city", "regime", "message"), [
    ("SP", "3550308", TaxRegimeCode.MEI, "outside reviewed ordinary"),
    ("MG", "3170206", TaxRegimeCode.NORMAL, "Emissor Nacional NFS-e nao comprovado"),
    ("SP", "3518800", TaxRegimeCode.NORMAL, "Guarulhos"),
])
def test_governed_plan_respects_issuer_regime_and_real_channel_guards(
    database, tmp_path, state, city, regime, message,
):
    world = _make_world(
        database, tmp_path, jurisdiction=BrazilianJurisdiction(state, city), tax_regime=regime,
    )
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match=message):
        _plan(world)
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("partition", ["host", "tenant", "unit"])
@pytest.mark.parametrize("foreign_kind", ["review", "service"])
def test_approved_foreign_references_cannot_cross_fiscal_partition(world, partition, foreign_kind):
    origin = world["authority"].scope
    ns = HostNamespace("fm.other-synthetic") if partition == "host" else HOST.namespace
    tenant = "other-account" if partition == "tenant" else origin.tenant_id
    unit = "other-unit" if partition == "unit" else origin.unit_id
    host = HostScope(ns, "other-external-tenant", "other-external-unit")
    binding = FiscalAccountBinding(
        binding_id="foreign-synthetic-binding", host_scope=host,
        fiscal_account_id=FiscalAccountId(tenant), fiscal_unit_id=FiscalUnitId(unit),
    )
    foreign_scope = binding.to_execution_scope(environment=HML, correlation_id="foreign")
    with world["db"]() as uow:
        if tenant != origin.tenant_id:
            uow.control_plane.add_organization(FiscalOrganization(tenant, "Other synthetic"))
        if (tenant, unit) != (origin.tenant_id, origin.unit_id):
            uow.control_plane.add_unit(FiscalUnitRegistration(
                tenant, unit, "Other synthetic", frozenset({HML}),
            ))
        uow.bindings.add(binding)
        foreign = GovernedRegistry(uow, foreign_scope, host.tenant_id, host.unit_id, KEY)
        ref = _approve(foreign, "service", "foreign-service", SERVICE)
        foreign_review = _approve(
            foreign, "review", "foreign-review", world["review_data"] | {
                "service_ref": {
                    "external_id": ref.external_id, "version": ref.version, "pin": ref.pin,
                },
            }, parse_service_review,
        )
        if foreign_kind == "service":
            local = GovernedRegistry(uow, origin, HOST.tenant_id, HOST.unit_id, KEY)
            local_review = _approve(
                local, "review", "local-review-foreign-service", world["review_data"] | {
                    "service_ref": {
                        "external_id": ref.external_id, "version": ref.version, "pin": ref.pin,
                    },
                }, parse_service_review,
            )
        else:
            local_review = foreign_review
        uow.commit()
    before = _contents(world["filename"])
    with pytest.raises(FiscalValidationError, match="governed record not found"):
        _plan(world, intent=replace(world["intent"], service=ref, review=local_review))
    assert _contents(world["filename"]) == before


@pytest.mark.parametrize("instant", [
    datetime(2026, 12, 8, 1, tzinfo=UTC),
    datetime(2026, 12, 8, 3, 2, tzinfo=UTC),
    datetime(2026, 12, 8, 12, tzinfo=UTC),
])
def test_shared_fixture_uses_brazilian_civil_competence(database, tmp_path, monkeypatch, instant):
    """Exercise midnight in UTC and in Sao Paulo, independent of runner clock."""
    import test_uir_1c2b1_service_preparation_admission as admission

    monkeypatch.setattr(admission, "NOW", instant)
    monkeypatch.setitem(globals(), "NOW", instant)
    world = _make_world(database, tmp_path)
    expected_date = (instant - timedelta(minutes=5)).astimezone(
        ZoneInfo("America/Sao_Paulo"),
    ).date()
    assert world["intent"].competence_date == expected_date
    before = _contents(world["filename"])
    result = _plan(world)
    assert result.document.competence_date == expected_date
    assert _contents(world["filename"]) == before
