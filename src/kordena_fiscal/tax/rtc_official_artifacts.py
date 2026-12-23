"""Catálogo canônico de artefatos oficiais RTC (C2 — R1-RTC).

Registra artefatos baixados e verificados por SHA-256 real sobre os bytes oficiais,
mantendo fail-closed para portais oficiais indisponíveis (ex.: HTTP 503 ou falha DNS).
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
    "integrity_unconfirmed",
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
        return self.verify_bytes(path.read_bytes())

    def verify_bytes(self, content: bytes) -> bool:
        """Valida exatamente os bytes que serão interpretados pelo consumidor."""
        if self.status != "downloaded_verified" or self.sha256 is None:
            raise FiscalValidationError(
                f"artefato {self.artifact_id} sem SHA-256 oficial verificado "
                f"(status={self.status}): {self.blocker_reason or 'indisponivel'}"
            )
        digest = hashlib.sha256(content).hexdigest()
        if digest != self.sha256:
            raise FiscalValidationError(
                f"divergencia de SHA-256 em {self.artifact_id}: "
                f"esperado={self.sha256}, observado={digest}"
            )
        if self.size_bytes is None or len(content) != self.size_bytes:
            raise FiscalValidationError(f"tamanho divergente em {self.artifact_id}")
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
            "para emissao em producao depende de homologacao integral e elegibilidade por operacao."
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
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason=(
            "ZIP oficial verificado (29 entradas, XSDs NF-e v4.00 e 20 eventos RTC); "
            "contem grupo base IS mas nao os novos campos da NT 2026.013-RTC (gInfAlcool/UB05a); "
            "mudanca de PL_010g_v1.03 para PL_010i_v1.02 requer homologacao SEFAZ."
        ),
        bundled_entries_count=29,
    ),
    "tabela_ccredpres_nfe": OfficialRtcArtifact(
        artifact_id="tabela_ccredpres_nfe",
        title="IT 2025.002 v.1.70 - Tabela de Codigo de Credito Presumido (cCredPres)",
        authority="SVRS / ENCAT Portal DF-e",
        source_url=(
            "https://dfe-portal.svrs.rs.gov.br/DFE/DownloadArquivoEstatico/"
            "?sistema=DFE&tipoArquivo=12&nomeArquivo=IT%202025.002%20v.1.70%20-%20cCredPres.xlsx"
        ),
        status="downloaded_verified",
        sha256="5afee01483e532b342700f8c2786f95ba6cf91a4e23ceccfbeb34bf1afef9ee1",
        size_bytes=32_574,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason=(
            "Planilha oficial SVRS baixada e verificada (13 codigos cCredPres 01..13, "
            "arts. 168-171, automotivo, ZFM e ALC); apropriacao em producao depende de homologacao."
        ),
        bundled_entries_count=13,
    ),
    "tabela_cclasstrib_ibs_cbs": OfficialRtcArtifact(
        artifact_id="tabela_cclasstrib_ibs_cbs",
        title="Tabela cClassTrib e CST IBS/CBS, IT 2025.002 v1.71",
        authority="SVRS / ENCAT Portal DF-e",
        source_url=(
            "https://dfe-portal.svrs.rs.gov.br/DFE/DownloadArquivoEstatico/"
            "?sistema=DFE&tipoArquivo=12&nomeArquivo=Tabela%20IT%202025.002%20"
            "v.1.71%20-%20cClassTrib.xlsx"
        ),
        status="downloaded_verified",
        sha256="d104ce4df4d2fd8ea6329ce794d8d8ce03855f3adc1692b99f5446d87c4c71f8",
        size_bytes=167_016,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Snapshot para revisão; não muda a autoridade de emissão.",
    ),
    "lc_214_2025_planalto": OfficialRtcArtifact(
        artifact_id="lc_214_2025_planalto",
        title="Lei Complementar n. 214, de 16 de janeiro de 2025 (texto compilado)",
        authority="Presidencia da Republica (Planalto)",
        source_url="https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm",
        status="downloaded_verified",
        sha256="3231d65e25816c6236a304acf3cd97c23c0d5a655166746e943f97179d9985ea",
        size_bytes=5_402_604,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason=(
            "Texto legal primario verificado (REIDI art. 106, revogacao RECAP/REINTEGRA, devolucao "
            "2027 art. 379, FCBF arts. 384-405)."
        ),
    ),
    "decreto_12955_2026_cbs": OfficialRtcArtifact(
        artifact_id="decreto_12955_2026_cbs",
        title="Decreto n. 12.955, de 29 de abril de 2026 (Regulamento da CBS)",
        authority="Presidencia da Republica (Planalto)",
        source_url="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d12955.htm",
        status="downloaded_verified",
        sha256="ffe35cea5d1b8013a86dcd1ba7862680be279fc88d28d99d51bcaa10f09763b3",
        size_bytes=3_410_281,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Regulamento da CBS verificado (REIDI art. 187, devolucao 2027 art. 603).",
    ),
    "lei_15588_2026_is": OfficialRtcArtifact(
        artifact_id="lei_15588_2026_is",
        title="Lei n. 15.588, de 15 de dezembro de 2026 (Aliquotas do Imposto Seletivo)",
        authority="Presidencia da Republica (Planalto)",
        source_url="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15588.htm",
        status="downloaded_verified",
        sha256="d6f7357185629b35ea3e088aed2e2cdfbba64f461ab28b7a7ca4ee41fbe52848",
        size_bytes=283_214,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason=(
            "Lei primaria verificada; emissao de IS segue fail-closed ate captura das planilhas "
            "cClassTribIS/NCMIS e novo XSD."
        ),
    ),
    "nt_2025_002_v1_61_cgibs": OfficialRtcArtifact(
        artifact_id="nt_2025_002_v1_61_cgibs",
        title="Nota Tecnica 2025.002-RTC v1.61 (Adequacoes NF-e/NFC-e IBS/CBS/IS)",
        authority="CGIBS / RFB / ENCAT",
        source_url=(
            "https://cgibs.gov.br/upload/arquivos/202612/"
            "18063654-acesse-a-nt-2025-002-v1-61-rtc-nf-e-ibs-cbs-is-atc-16-cgibs-e-rfb-1.pdf"
        ),
        status="downloaded_verified",
        sha256="d1d27d4679bf997662fa563a8e79422fcca96476f9a8f25deb358d1e3086e6cf",
        size_bytes=2_110_414,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason=(
            "Espelho CGIBS verificado; homologacao de eventos e notas de debito/credito "
            "pendente."
        ),
    ),
    "ec_132_2023_planalto": OfficialRtcArtifact(
        artifact_id="ec_132_2023_planalto",
        title="Emenda Constitucional n. 132, de 20 de dezembro de 2023",
        authority="Presidencia da Republica (Planalto)",
        source_url="https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm",
        status="downloaded_verified",
        sha256="d79c2fe13096b2518f65d9bda81e86bbb4d144e9f7e7e7e799526d98ad6c71fc",
        size_bytes=510_399,
        verified_at="2026-12-19",
        transmission_ready=False,
    ),
    "lc_227_2026_planalto": OfficialRtcArtifact(
        artifact_id="lc_227_2026_planalto",
        title="Lei Complementar n. 227, de 13 de janeiro de 2026 (CGIBS / Estoque ICMS-ST / FCP)",
        authority="Presidencia da Republica (Planalto)",
        source_url="https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm",
        status="downloaded_verified",
        sha256="f0774da0322fa8d15cecba2e038044300f8dc3275938a3e3faa47d9543a9219a",
        size_bytes=1_334_089,
        verified_at="2026-12-19",
        transmission_ready=False,
    ),
    "portaria_rfb_635_2025_dou": OfficialRtcArtifact(
        artifact_id="portaria_rfb_635_2025_dou",
        title="Portaria RFB n. 635, de 31 de dezembro de 2025 (Habilitacao FCBF)",
        authority="Receita Federal do Brasil / Diario Oficial da Uniao",
        source_url=(
            "https://www.in.gov.br/en/web/dou/-/portaria-rfb-n-635-de-31-de-dezembro-de-2025-679016256"
        ),
        status="integrity_unconfirmed",
        sha256=None,
        size_bytes=None,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="A cópia do acervo e o manifesto divergem; aguarda original confirmado.",
    ),
    "sefaz_es_cbenef_20261112": OfficialRtcArtifact(
        artifact_id="sefaz_es_cbenef_20261112",
        title="Tabela cBenef x CST SEFAZ-ES de 12/11/2026",
        authority="Secretaria da Fazenda do Espírito Santo",
        source_url=(
            "https://sefaz.es.gov.br/media/Acesso%20Rapido/"
            "codigos-de-beneficios-fiscais-cbenef.xlsx?v=1794503723000"
        ),
        status="downloaded_verified",
        sha256="a4571e74f324b6afa8081f0090fc2195e702839e5f28972286633bedacd78f10",
        size_bytes=49_339,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Conferência documental de CST e vigência não é autorização para emissão.",
        bundled_entries_count=249,
    ),
    "sefaz_rs_cbenef_20261214": OfficialRtcArtifact(
        artifact_id="sefaz_rs_cbenef_20261214",
        title="Tabela cBenef x CST da Receita Estadual RS de 14/12/2026",
        authority="Receita Estadual do Rio Grande do Sul",
        source_url=(
            "https://atendimento.receita.rs.gov.br/upload/arquivos/202612/"
            "14102521-tabela-cbenef-x-cst-14-12-2026.xlsx"
        ),
        status="downloaded_verified",
        sha256="09be989883e832f27f81a77f578dd42fd18078a6c0df0bfef032d4e31757b162",
        size_bytes=100_314,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Conferência documental de CST e vigência não é autorização para emissão.",
        bundled_entries_count=541,
    ),
    "sefaz_go_in_1518_2022_cbenef": OfficialRtcArtifact(
        artifact_id="sefaz_go_in_1518_2022_cbenef",
        title="Instrucao Normativa n. 1.518/2022-GSE consolidada ate IN 1.615/25-GSE (cBenef GO)",
        authority="Secretaria de Estado da Economia de Goias (SEFAZ-GO)",
        source_url=(
            "https://appasp.economia.go.gov.br/legislacao/arquivos/Secretario/IN/IN_1518_2022.htm"
        ),
        status="downloaded_verified",
        sha256="337ffe1a604398d2e624f0a3f865cdd6cab8ebe0efd669594d49804e32d9ca7b",
        size_bytes=4_015_284,
        verified_at="2026-12-19",
        transmission_ready=False,
        bundled_entries_count=303,
    ),
    "nt_2026_013_rtc_is": OfficialRtcArtifact(
        artifact_id="nt_2026_013_rtc_is",
        title="Nota Tecnica 2026.013-RTC v1.00 - Imposto Seletivo na NF-e e NFC-e",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url=(
            "https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=BEIigWk%2BJUg%3D"
        ),
        status="downloaded_verified",
        sha256="33db71a95ab7f119da17c6a4945baf754c26bc6add425ee766c5b18a9b45a69d",
        size_bytes=504_502,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Copia do proprietario com hash local; sem autorizacao de emissao.",
    ),
    "it_2026_004_is": OfficialRtcArtifact(
        artifact_id="it_2026_004_is",
        title="Informe Tecnico 2026.004 v1.00 - Tabelas do Imposto Seletivo (cClassTribIS e NCMIS)",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url="https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=7/pL4JcNqWM=",
        status="downloaded_verified",
        sha256="33b8a323f7650d916c13639d9550d4bb079f471888c3594e335b19fb256a474d",
        size_bytes=365_256,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Copia do proprietario com hash local; sem autorizacao de emissao.",
    ),
    "tabela_cclasstribis_nfe": OfficialRtcArtifact(
        artifact_id="tabela_cclasstribis_nfe",
        title="IT 2026.004 v.1.00 - Tabela cClassTribIS (abas cClassIS e CSTIS)",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url="https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=nJEwqis0Fl8=",
        status="downloaded_verified",
        sha256="d550237017a76bb4871c0f81c0ca76869ce22014a6868de133e65ef4d4559f6b",
        size_bytes=27_655,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Copia do proprietario com hash local; sem autorizacao de emissao.",
        bundled_entries_count=44,
    ),
    "tabela_ncmis_nfe": OfficialRtcArtifact(
        artifact_id="tabela_ncmis_nfe",
        title="IT 2026.004 v.1.00 - Tabela NCMIS (aba ncm x extipi)",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url="https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=4IkCi0Sj3AY=",
        status="downloaded_verified",
        sha256="ea82bb528df66cf94971e013c08ebd432490ef1130ea8bb4abd42728410f5440",
        size_bytes=18_159,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Copia do proprietario com hash local; sem autorizacao de emissao.",
        bundled_entries_count=149,
    ),
    "it_2025_002_v1_70_pdf": OfficialRtcArtifact(
        artifact_id="it_2025_002_v1_70_pdf",
        title="Informe Tecnico 2025.002 v1.70 - IBS/CBS (historico)",
        authority="Portal Nacional da NF-e (RFB / ENCAT)",
        source_url="https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=h9o7idH%20OcI%3D",
        status="downloaded_verified",
        sha256="cbf61d15fce46101df9c17737a68fc577b058b3b81c0d9b78382f831ed56d83f",
        size_bytes=4_684_152,
        verified_at="2026-12-19",
        transmission_ready=False,
        blocker_reason="Copia do proprietario com hash local; sem autorizacao de emissao.",
    ),
    "sefaz_rj_cbenef": OfficialRtcArtifact(
        artifact_id="sefaz_rj_cbenef",
        title=(
            "Tabela de Codigos de Beneficios Fiscais (cBenef) - SEFAZ-RJ (Res. SEFAZ 720/14 e "
            "13/19)"
        ),
        authority="Secretaria de Estado de Fazenda do Rio de Janeiro (SEFAZ-RJ)",
        source_url="https://portal.fazenda.rj.gov.br/dfe/beneficios-fiscais/",
        status="external_unavailable",
        sha256=None,
        size_bytes=None,
        verified_at="2026-12-20",
        transmission_ready=False,
        blocker_reason=(
            "Download direto pelo portal bloqueado (pagina de bloqueio de IP em 19/12/2026); "
            "a copia do proprietario de 04/12/2026 esta em sefaz_rj_cbenef_20261204."
        ),
    ),
    "sefaz_rj_cbenef_20261204": OfficialRtcArtifact(
        artifact_id="sefaz_rj_cbenef_20261204",
        title="Tabela codigo de beneficio x CST da SEFAZ-RJ atualizada em 04/12/2026",
        authority="Secretaria de Estado de Fazenda do Rio de Janeiro (SEFAZ-RJ)",
        source_url="https://portal.fazenda.rj.gov.br/dfe/beneficios-fiscais/",
        status="downloaded_verified",
        sha256="f52bd42c90fa5d7d68de99cc36f31c76380d9303605ab29b72afb11f7f864aa0",
        size_bytes=705_649,
        verified_at="2026-12-20",
        transmission_ready=False,
        blocker_reason=(
            "Copia do proprietario baixada da pagina de Beneficios Fiscais da SEFAZ-RJ, com "
            "hash local; o PDF nao traz o endereco. Conferencia documental nao autoriza emissao."
        ),
        bundled_entries_count=650,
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
