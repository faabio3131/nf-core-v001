"""Versioned fiscal capability declarations; intentionally empty in UIR 1C-0a.

A future declaration requires reviewed evidence and its own authorized change.
No geography, fiscal document, action or readiness is inferred here.
"""

from .jurisdiction import JurisdictionCapabilityRule

DECLARATION_VERSION = 1
CAPABILITY_DECLARATIONS: tuple[JurisdictionCapabilityRule, ...] = ()
