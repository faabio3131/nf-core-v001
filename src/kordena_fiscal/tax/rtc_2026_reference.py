"""Alíquotas de teste do IBS/CBS em 2026: fonte única para prévia e pré-auditoria.

LC 214/2025 (atualizada pela LC 227/2026), arts. 343, 346 e 348: em 2026 a CBS é
cobrada a 0,9% e o IBS a 0,1% (estadual), sem parcela municipal. O documento fiscal
destaca esses valores a título informativo, compensáveis com PIS/Cofins.
https://www2.camara.leg.br/legin/fed/leicom/2025/
leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.html
"""

from __future__ import annotations

from decimal import Decimal

RTC_2026_IBS_STATE_RATE = Decimal("0.1")
RTC_2026_IBS_MUNICIPAL_RATE = Decimal("0")
RTC_2026_CBS_RATE = Decimal("0.9")
RTC_2026_SOURCE = "LC 214/2025 (atualizada), arts. 343, 346 e 348"
