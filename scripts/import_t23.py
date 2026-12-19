"""Extract the dated eSocial nature catalogue. Only accept the reviewed NT08 artifact."""

import json
import sys
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lxml import html

SOURCE = "https://www.gov.br/esocial/++api++/pt-br/documentacao-tecnica/leiautes-esocial-versao-s-1-3-nt-08-2026/tabelas.html/@@download/file"
raw = Path(sys.argv[1]).read_bytes()
if sha256(raw).hexdigest() != "705e3257e1b4f86c0ac9abd46d860dbc66392e2f2016b2e6409099544ff24f2c":
    raise SystemExit("Review new eSocial source before import")
rows = []
for tr in html.fromstring(raw.decode("utf8")).xpath('//*[@id="t_03"]/ancestor::table[1]//tr[td]')[
    1:
]:
    code, name, _, start, end, _flag = [" ".join(c.text_content().split()) for c in tr]
    rows.append(
        dict(
            code=code,
            name=name,
            start=datetime.strptime(start, "%d/%m/%Y").date().isoformat(),
            end=None if end == "-" else datetime.strptime(end, "%d/%m/%Y").date().isoformat(),
        )
    )
if len(rows) != 216:
    raise SystemExit("Incomplete Tabela 03")
print(
    json.dumps(
        dict(source=SOURCE, sha256=sha256(raw).hexdigest(), rows=rows), ensure_ascii=False, indent=2
    )
)
