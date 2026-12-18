"""R1-FOLHA: every reviewed eSocial form in the Portal is reachable from its menu.

Rounds 020, 036 and 037 built forms that the event selector never listed, so the
screens existed but no user could open them. This pins menu and forms together.
"""

from __future__ import annotations

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "portal" / "app.js"


def test_every_reviewed_event_form_is_listed_in_the_selector() -> None:
    text = APP.read_text(encoding="utf-8")
    start = text.index('"Selecione outro evento para revisar"')
    menu = text[start : text.index("choice.add(new Option(label", start)]
    listed = set(re.findall(r'"(S-\d{4}) ', menu))
    body = text[text.index("choice.onchange=", start) : text.index("const reviewForm", start)]
    forms = set(re.findall(r'code===("S-\d{4}")', body)) | set(
        re.findall(r'"(S-\d{4})"', "".join(re.findall(r"\[([^\]]*)\]\.includes\(code\)", body)))
    )
    forms = {code.strip('"') for code in forms}
    assert forms, "no reviewed forms found"
    assert forms <= listed, f"forms without a menu entry: {sorted(forms - listed)}"
    assert {"S-2210", "S-2220", "S-2240", "S-2231", "S-2298", "S-2306"} <= listed
