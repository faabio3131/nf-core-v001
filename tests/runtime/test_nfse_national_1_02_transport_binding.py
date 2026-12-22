"""The SEFIN transport binds the DPS contract to its environment profile.

A 1.02 DPS can never ride a 1.01 endpoint configuration (and production has no
1.02 contract at all); the refusal happens before dispatch evidence or HTTP.
"""
from unittest.mock import Mock

import pytest
from lxml import etree
from test_nfv1_nfse_dps_builder_and_preaudit_wiring import _certificate, _request

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.gateway.nfse_nacional_homologation import NfseNacionalHomologationGateway
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps, build_signed_dps
from kordena_fiscal.xml.nfse_national_profiles import NFSE_1_02_PROFILE


def _gateway(builder, exchange, record):
    certificate = _certificate()
    return NfseNacionalHomologationGateway(
        resolve_certificate=lambda scope, cnpj: certificate,
        build_signed_dps=builder, exchange=exchange, record_dispatch=record, environ={},
    )


def test_1_02_dps_is_refused_by_the_1_01_bound_environment_before_any_byte():
    exchange, record = Mock(), Mock()
    gateway = _gateway(
        lambda request, material: build_signed_dps(
            request, material, schema_profile=NFSE_1_02_PROFILE,
        ),
        exchange, record,
    )
    # Refused by the 1.01-bound contract checks (receipt identity / profile
    # binding), never sent and never recorded as dispatched.
    with pytest.raises(FiscalValidationError):
        gateway._prepare_dispatch(_request())
    exchange.assert_not_called()
    record.assert_not_called()


def test_default_sefin_builder_still_matches_its_1_01_environment():
    exchange, record = Mock(), Mock()
    gateway = _gateway(build_sefin_signed_dps, exchange, record)
    environment_profile = gateway._prepare_dispatch(_request())[-1]
    assert environment_profile.schema_version == "1.01"
    record.assert_called_once()
    signed_dps = record.call_args.args[2]
    assert etree.fromstring(signed_dps).get("versao") == "1.01"
    exchange.assert_not_called()
