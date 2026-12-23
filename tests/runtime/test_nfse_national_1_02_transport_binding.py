"""The SEFIN transport binds the DPS contract to its environment profile.

Produção restrita is bound to DPS 1.02 by default (1.01 only as an explicit host
rollback); a DPS of the other layout can never ride that configuration (and
production has no 1.02 contract at all). Refusals happen before dispatch
evidence or HTTP.
"""
from unittest.mock import Mock

import pytest
from lxml import etree
from test_nfv1_nfse_dps_builder_and_preaudit_wiring import _certificate, _request

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.gateway.nfse_nacional_homologation import NfseNacionalHomologationGateway
from kordena_fiscal.gateway.nfse_national_environment import ENV_HOMOLOGATION_DPS_VERSION
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps, build_signed_dps
from kordena_fiscal.xml.nfse_national_profiles import NFSE_1_02_PROFILE, NT009_RESTRICTED_PROFILE


def _gateway(builder, exchange, record):
    certificate = _certificate()
    return NfseNacionalHomologationGateway(
        resolve_certificate=lambda scope, cnpj: certificate,
        build_signed_dps=builder, exchange=exchange, record_dispatch=record, environ={},
    )


def test_1_01_dps_is_refused_by_the_1_02_bound_homologation_before_any_byte(monkeypatch):
    monkeypatch.delenv(ENV_HOMOLOGATION_DPS_VERSION, raising=False)
    exchange, record = Mock(), Mock()
    gateway = _gateway(
        lambda request, material: build_signed_dps(
            request, material, schema_profile=NT009_RESTRICTED_PROFILE,
        ),
        exchange, record,
    )
    # Refused by the 1.02-bound contract checks (receipt identity / profile
    # binding), never sent and never recorded as dispatched.
    with pytest.raises(FiscalValidationError):
        gateway._prepare_dispatch(_request())
    exchange.assert_not_called()
    record.assert_not_called()


def test_default_sefin_builder_matches_its_1_02_homologation_environment(monkeypatch):
    monkeypatch.delenv(ENV_HOMOLOGATION_DPS_VERSION, raising=False)
    exchange, record = Mock(), Mock()
    gateway = _gateway(build_sefin_signed_dps, exchange, record)
    environment_profile = gateway._prepare_dispatch(_request())[-1]
    assert environment_profile.schema_version == "1.02"
    record.assert_called_once()
    assert record.call_args.args[1] == NFSE_1_02_PROFILE
    signed_dps = record.call_args.args[2]
    assert etree.fromstring(signed_dps).get("versao") == "1.02"
    exchange.assert_not_called()


def test_host_rollback_binds_homologation_back_to_1_01(monkeypatch):
    monkeypatch.setenv(ENV_HOMOLOGATION_DPS_VERSION, "1.01")
    exchange, record = Mock(), Mock()
    certificate = _certificate()
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=lambda scope, cnpj: certificate,
        build_signed_dps=build_sefin_signed_dps, exchange=exchange, record_dispatch=record,
        environ={ENV_HOMOLOGATION_DPS_VERSION: "1.01"},
    )
    environment_profile = gateway._prepare_dispatch(_request())[-1]
    assert environment_profile.schema_version == "1.01"
    assert record.call_args.args[1] == NT009_RESTRICTED_PROFILE
    assert etree.fromstring(record.call_args.args[2]).get("versao") == "1.01"
    exchange.assert_not_called()
