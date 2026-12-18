"""Catálogo canônico de artefatos oficiais RTC (C2 — R1-RTC).

Registra artefatos baixados e verificados por SHA-256 real sobre os bytes oficiais,
mantendo fail-closed para portais oficiais indisponíveis (ex.: HTTP 503).
Nenhum hash, tabela ou alíquota é inventado.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kordena_fiscal.domain import FiscalValidationError

ArtifactStatus = Literal[
    "downloaded_verified",
    "external_unavailable",
    "pending_official_publication",
]


@dataclass(frozen=True, slots=True)
class OfficialRtcArtifact:
    artifact_id: str
    title: str
    authority: str
    source_url: str
    status: ArtifactStatus
    sha256: str | None
    size_bytes: int | None
    verified_at: str
    transmission_ready: bool
    blocker_reason: str | None = None
    bundled_entries_count: int | None = None

    def verify_file(self, path: Path) -> bool:
        """Verifica integridade SHA-256 real de um arquivo local contra o catálogo."""
        if self.sha256 is None:
            raise FiscalValidationError(
                f"artefato {self.artifact_id} sem SHA-256 oficial verificado "
                f"(status={self.status}): {self.blocker_reason or 'indisponivel'}"
            )
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != self.sha256:
            raise FiscalValidationError(
                f"divergencia de SHA-256 em {self.artifact_id}: "
                f"esperado={self.sha256}, observado={digest}"
            )
        return True


OFFICIAL_RTC_ARTIFACTS: dict[str, OfficialRtcArtifact] = {
    "resolucao_cgibs_06_2026": OfficialRtcArtifact(
        artifact_id="resolucao_cgibs_06_2026",
        title="Resolucao CGIBS n. 6, de 30 de abril de 2026 (Regulamento do IBS)",
        authority="Comite Gestor do IBS (CGIBS)",
        source_url=(
            "https://www.cgibs.gov.br/upload/arquivos/202604/"
            "30084927-res-cgibs-n-6-30-abr-2026-regulamenta-o-ibs.pdf"
        ),
        status="downloaded_verified",
        sha256="9ed7032ef9c25bbee51bdb5e90f60e1ad01a2bf56cb41a28221c3db7f61d419a",
        size_bytes=2_896_452,
        verified_at="2026-12-18",
        transmission_ready=False,
        blocker_reason=(
            "PDF oficial baixado e verificado (SHA-256 real); incorporacao normativa "
            "para emissao em producao depende de homologacao integral e Tabela cCredPres."
        ),
    ),
    "pl_010i_v1_02_nfe": OfficialRtcArtifact(
        artifact_id="pl_010i_v1_02_nfe",
        title="Pacote de Liberacao NF-e/NFC-e PL_010i_v1.02 (NT 2025.002 v1.60 / NT 2026.011)",
        authority="SVRS / ENCAT Portal DF-e",
        source_url=(
            "https://dfe-portal.svrs.rs.gov.br/NFE/DownloadArquivoEstatico/"
            "?sistema=NFE&tipoArquivo=2&nomeArquivo=PL_010i_v1.02.zip"
        ),
        status="downloaded_verified",
        sha256="47816c411efac8b585e98d2f7526e9ccf30c96aa4824599f3684270adaf5f25b",
        size_bytes=74_509,
        verified_at="2026-12-18",
        transmission_ready=False,
        blocker_reason=(
            "ZIP oficial baixado e verificado (29 entradas, XSDs NF-e v4.00 e 20 eventos RTC); "
            "migracao do snapshot embarcado PL_010g_v1.03 -> PL_010i_v1.02 "
            "requer homologacao SEFAZ."
        ),
        bundled_entries_count=29,
    ),
    "tabela_ccredpres_nfe": OfficialRtcArtifact(
        artifact_id="tabela_ccredpres_nfe",
        title="Tabela de Codigo de Credito Presumido (cCredPres) NF-e/NFC-e",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url="https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=MIrogWJTf2w=",
        status="external_unavailable",
        sha256=None,
        size_bytes=None,
        verified_at="2026-12-18",
        transmission_ready=False,
        blocker_reason=(
            "Portal Nacional NF-e retornou HTTP 503 em 2026-12-18; "
            "fail-closed mantido ate captura oficial com SHA-256 verificado."
        ),
    ),
}


def get_official_rtc_artifact(artifact_id: str) -> OfficialRtcArtifact:
    artifact = OFFICIAL_RTC_ARTIFACTS.get(artifact_id)
    if artifact is None:
        raise FiscalValidationError(f"artefato oficial RTC desconhecido: {artifact_id}")
    return artifact


def require_artifact_verified(artifact_id: str) -> OfficialRtcArtifact:
    """Exige artefato com status downloaded_verified e SHA-256 real (fail-closed)."""
    artifact = get_official_rtc_artifact(artifact_id)
    if artifact.status != "downloaded_verified" or not artifact.sha256:
        raise FiscalValidationError(
            f"artefato oficial {artifact_id} indisponivel ou nao verificado "
            f"(status={artifact.status}): {artifact.blocker_reason}"
        )
    return artifact


def list_official_rtc_artifacts() -> tuple[OfficialRtcArtifact, ...]:
    return tuple(OFFICIAL_RTC_ARTIFACTS.values())
