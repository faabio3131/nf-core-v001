"""R1-FOLHA-039: S-3000 (evtExclusao), the exclusion of an event already received.

The event is built from facts the eSocial returned, never invented: ``receipt``
is the receipt number ({nrRecEvt}, XSD TS_nrRecibo) of the event to exclude.
When the homologation transmission ledger is given (``application.
esocial_transmission``), the receipt must be one it recorded for the same event
type and employer; otherwise the reviewer attaches the receipt and its evidence.

XSD rules applied (S-1.3, NT 08/2026, evtExclusao.xsd):
- {ideTrabalhador/cpfTrab} mandatory for S-2190 to S-2420 and for S-1200 to S-1210;
- {ideFolhaPagto} mandatory for S-1200 to S-1280 and S-1300;
- {indApuracao} mandatory and exclusive for S-1200, S-1202, S-1207, S-1280, S-1300;
  {perApur} may be a year only when {indApuracao} = 2.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Literal, Self

from lxml import etree
from pydantic import Field, model_validator

from kordena_fiscal.application.esocial_projection import preview_envelope, preview_node
from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Conflict, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf

RECEIPT = r"^1\.[0-9]\.[0-9]{19}$"
# Events NFCore builds that the S-3000 may exclude (tables S-1000..S-1080 are
# excluded by their own events, and S-1298/S-1299 are reopened, not excluded).
EXCLUDABLE = (
    "S-1200",
    "S-1210",
    "S-2190",
    "S-2200",
    "S-2205",
    "S-2206",
    "S-2210",
    "S-2220",
    "S-2230",
    "S-2231",
    "S-2240",
    "S-2298",
    "S-2299",
    "S-2300",
    "S-2306",
    "S-2399",
)
WORKER_EVENTS = {code for code in EXCLUDABLE if code.startswith("S-2")} | {"S-1200", "S-1210"}
PAYROLL_EVENTS = {"S-1200", "S-1210"}
ASSESSMENT_EVENTS = {"S-1200"}


class Exclusion(ContractModel):
    event: Literal["S-3000"]
    excluded_event: Literal[
        "S-1200", "S-1210", "S-2190", "S-2200", "S-2205", "S-2206", "S-2210", "S-2220",
        "S-2230", "S-2231", "S-2240", "S-2298", "S-2299", "S-2300", "S-2306", "S-2399",
    ]
    receipt: Annotated[str, Field(pattern=RECEIPT)]
    cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")] | None = None
    assessment: Literal["1", "2"] | None = None
    period: Annotated[str, Field(pattern=r"^20[0-9]{2}(-(0[1-9]|1[0-2]))?$")] | None = None
    reason: Annotated[str, Field(min_length=3, max_length=500)]
    review: Ref

    @model_validator(mode="after")
    def _groups(self) -> Self:
        worker = self.excluded_event in WORKER_EVENTS
        payroll = self.excluded_event in PAYROLL_EVENTS
        assessment = self.excluded_event in ASSESSMENT_EVENTS
        if worker != (self.cpf is not None):
            raise ValueError("cpfTrab only and always for worker events")
        if payroll != (self.period is not None):
            raise ValueError("perApur only and always for payroll events")
        if assessment != (self.assessment is not None):
            raise ValueError("indApuracao only and always for S-1200")
        if self.period is not None and len(self.period) == 4 and self.assessment != "2":
            raise ValueError("a year-only period requires indApuracao 2 (13º)")
        if self.cpf is not None:
            Cpf(self.cpf)
        return self


def exclusion_xml(
    req: Exclusion,
    *,
    issuer: Cnpj,
    now: datetime,
    ledger: Mapping[str, tuple[str, str]] | None = None,
) -> tuple[bytes, str]:
    """Unsigned S-3000 preview. ``ledger`` maps receipt -> (event code, employer).

    With a ledger, the receipt must have been recorded by the homologation
    transmission for the same event and employer root; an unknown receipt fails.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone required")
    if not issuer.value.isdigit():
        raise Conflict("ESOCIAL_ISSUER_UNSUPPORTED")
    if ledger is not None:
        recorded = ledger.get(req.receipt)
        if recorded is None or recorded != (req.excluded_event, issuer.value[:8]):
            raise Conflict("ESOCIAL_RECEIPT_UNKNOWN")
    source = digest(["nfcore.esocial.exclusion/1", issuer.value, req.model_dump(mode="json")])
    root, event = preview_envelope("S-3000", issuer, source, now)
    info = preview_node(event, "infoExclusao")
    preview_node(info, "tpEvento", req.excluded_event)
    preview_node(info, "nrRecEvt", req.receipt)
    if req.cpf is not None:
        preview_node(preview_node(info, "ideTrabalhador"), "cpfTrab", req.cpf)
    if req.period is not None:
        sheet = preview_node(info, "ideFolhaPagto")
        if req.assessment is not None:
            preview_node(sheet, "indApuracao", req.assessment)
        preview_node(sheet, "perApur", req.period)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source
