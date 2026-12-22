"""Exercise the router and pre-dispatch ports without a certificate or network."""
from datetime import UTC, date, datetime
from unittest import TestCase
from unittest.mock import Mock, patch

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalEnvironment,
    FiscalValidationError,
    TaxRegimeCode,
)
from kordena_fiscal.gateway.nfse_nacional_homologation import (
    NACIONAL_HOMOLOGATION_PROVIDER_ID,
    NfseNacionalHomologationGateway,
    NfsePreDispatchError,
    OfficialNfseTransportError,
)
from kordena_fiscal.gateway.nfse_national_query import NfseNationalHomologationQueryGateway
from kordena_fiscal.issuance.nfe_nfse import NfseAuthorizationRequest, NfseCanonicalDocument
from kordena_fiscal.runtime.canonical_fiscal_composition import _GovernedNfseRouter


class RsRoutingTests(TestCase):
    def setUp(self):
        self.request = Mock(spec=NfseAuthorizationRequest, document=Mock())
        self.doc = self.request.document
        self.doc.scope = ExecutionScope(
            tenant_id="tenant-a", unit_id="unit-a", environment=FiscalEnvironment.HOMOLOGATION,
            correlation_id="rs-test", host_namespace="host-a",
        )
        self.doc.issuer.address.jurisdiction = BrazilianJurisdiction("RS", "4303103")
        self.doc.issuer.tax_regime = TaxRegimeCode.NORMAL
        self.doc.issued_at = datetime(2027, 1, 3, 18, tzinfo=UTC)
        self.doc.competence_date = date(2027, 1, 3)
        self.app, self.national, self.recovery, self.local = Mock(), Mock(), Mock(), Mock()
        self.app.resolve_configured_provider_id.return_value = NACIONAL_HOMOLOGATION_PROVIDER_ID
        self.router = _GovernedNfseRouter(
            application=self.app, national=self.national, extrema=None,
            national_query=self.recovery, municipal_issuance={"legacy": self.local},
        )

    def test_wrong_binding_refused_before_claim_and_on_direct_send(self):
        with self.assertRaisesRegex(FiscalValidationError, "RS NFS-e"):
            self.router.validate_pre_dispatch(self.request)
        with self.assertRaisesRegex(FiscalValidationError, "RS NFS-e"):
            self.router.authorize(self.request)
        self.national.validate_pre_dispatch.assert_not_called()
        self.national.authorize.assert_not_called()

    def test_cutover_accepts_only_exact_national_binding(self):
        self.doc.issued_at = datetime(2027, 1, 4, 3, tzinfo=UTC)
        self.doc.competence_date = date(2027, 1, 4)
        self.router.validate_pre_dispatch(self.request)
        self.national.validate_pre_dispatch.assert_called_once_with(self.request)
        self.app.resolve_configured_provider_id.return_value = "legacy"
        with self.assertRaisesRegex(FiscalValidationError, "RS NFS-e"):
            self.router.authorize(self.request)
        self.local.authorize.assert_not_called()
        self.national.authorize.assert_not_called()

    def test_leopoldo_rejects_local_binding(self):
        self.doc.issuer.address.jurisdiction = BrazilianJurisdiction("RS", "4318705")
        self.app.resolve_configured_provider_id.return_value = "legacy"
        with self.assertRaisesRegex(FiscalValidationError, "RS NFS-e"):
            self.router.authorize(self.request)
        self.local.authorize.assert_not_called()

    def test_recovery_resolves_query_only_and_does_not_issue(self):
        self.router.query(self.request)
        args = self.app.resolve_configured_provider_id.call_args.kwargs
        self.assertEqual(args["operation"], "query")
        self.assertIs(args["scope"], self.doc.scope)
        self.assertEqual(args["jurisdiction"], self.doc.issuer.address.jurisdiction)
        self.recovery.query.assert_called_once_with(self.request)
        self.national.authorize.assert_not_called()
        self.app.resolve_configured_provider_id.return_value = "legacy"
        with self.assertRaises(FiscalValidationError):
            self.router.query(self.request)
        self.recovery.query.assert_called_once()

    def test_no_sefin_query_from_reconstructed_serial(self):
        certificate, get = Mock(), Mock()
        self.doc.dps_number = 123
        gateway = NfseNationalHomologationQueryGateway(
            provider_resolver=self.app, resolve_certificate=certificate,
            load_dispatch=lambda request: None, exchange_get=get, environ={},
        )
        with self.assertRaisesRegex(OfficialNfseTransportError, "original SEFIN dispatch"):
            gateway.query(self.request)
        certificate.assert_not_called()
        get.assert_not_called()

    def test_direct_gateway_fails_before_signing_or_http(self):
        certificate, signer, exchange, record = Mock(), Mock(), Mock(), Mock()
        gateway = NfseNacionalHomologationGateway(
            resolve_certificate=certificate, build_signed_dps=signer,
            exchange=exchange, record_dispatch=record, environ={},
        )
        with self.assertRaisesRegex(NfsePreDispatchError, "RS NFS-e"):
            gateway.authorize(self.request)
        for port in (certificate, signer, record, exchange):
            port.assert_not_called()

    def test_direct_application_rejects_before_number_reservation(self):
        doc = Mock(
            spec=NfseCanonicalDocument, issuer=self.doc.issuer, scope=self.doc.scope,
            dps_number=None, document_id="rs-test", issued_at=self.doc.issued_at,
            competence_date=self.doc.competence_date,
        )
        uow = Mock()
        uow.lifecycle.get.return_value = None
        with self.assertRaisesRegex(FiscalValidationError, "RS NFS-e"):
            FiscalApplicationService._prepare_nfse_authorization_in_uow(
                self.app, uow, doc, occurred_at=doc.issued_at,
                retention=Mock(spec=RetentionPolicyMetadata),
            )
        kwargs = self.app.resolve_configured_provider_id.call_args.kwargs
        self.assertIs(kwargs["unit_of_work"], uow)
        uow.dps_sequences.reserve.assert_not_called()
        uow.idempotency.reserve.assert_not_called()

    def test_future_dps_cannot_force_cutover_today(self):
        self.doc.issued_at = datetime(2027, 1, 4, 3, tzinfo=UTC)
        self.doc.competence_date = date(2027, 1, 4)
        cert = Mock()
        gateway = NfseNacionalHomologationGateway(
            resolve_certificate=cert, build_signed_dps=Mock(), exchange=Mock(), environ={},
        )
        with patch("kordena_fiscal.gateway.nfse_nacional_homologation.datetime") as clock:
            clock.now.return_value = datetime(2027, 1, 4, 2, 59, 59, tzinfo=UTC)
            with self.assertRaisesRegex(NfsePreDispatchError, "future issue instant"):
                gateway.authorize(self.request)
        cert.assert_not_called()

    def test_query_cannot_use_another_documents_dispatch(self):
        certificate = Mock()
        self.request.request_fingerprint = "a" * 64
        gateway = NfseNationalHomologationQueryGateway(
            provider_resolver=self.app, resolve_certificate=certificate,
            load_dispatch=lambda request: Mock(request_fingerprint="b" * 64),
            exchange_get=Mock(), environ={},
        )
        with self.assertRaisesRegex(OfficialNfseTransportError, "original SEFIN dispatch"):
            gateway.query(self.request)
        certificate.assert_not_called()

    def test_historical_national_dps_keeps_its_own_query_gate(self):
        # Archived national DPS can predate the general change (e.g. Simples).
        self.doc.issuer.tax_regime = TaxRegimeCode.SIMPLES_NACIONAL
        self.request.request_fingerprint = "a" * 64
        evidence = Mock(request_fingerprint=self.request.request_fingerprint)
        evidence.identity.dps_id = "archived"
        loader = Mock(return_value=evidence)
        certificate = Mock(side_effect=RuntimeError("synthetic certificate boundary"))
        get = Mock()
        gateway = NfseNationalHomologationQueryGateway(
            provider_resolver=self.app, resolve_certificate=certificate,
            load_dispatch=loader, exchange_get=get, environ={},
        )
        self.app.resolve_provider_id.return_value = "legacy"
        with self.assertRaisesRegex(OfficialNfseTransportError, "not bound"):
            gateway.query(self.request)
        certificate.assert_not_called()
        self.app.resolve_provider_id.return_value = NACIONAL_HOMOLOGATION_PROVIDER_ID
        with self.assertRaisesRegex(RuntimeError, "synthetic certificate boundary"):
            gateway.query(self.request)
        loader.assert_called_with(self.request)
        self.assertEqual(self.app.resolve_provider_id.call_args.kwargs["operation"], "query")
        certificate.assert_called_once_with(self.doc.scope, self.doc.issuer.cnpj.value)
        get.assert_not_called()
