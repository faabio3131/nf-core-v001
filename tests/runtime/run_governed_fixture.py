"""Start the real NFCore governed Bridge on loopback with synthetic data only.

Run from repository root with PYTHONPATH=src: python tests/runtime/run_governed_fixture.py
--output /tmp/nfcore-governed-fixture.json --port 8765
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

# Standalone test fixture, not a production runtime entrypoint.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))



def main() -> None:
    from test_bling_canonical import mapping, signing_material
    from test_governed_sales_http import (
        PREPARE,
        PROPOSE,
        RECIPIENT,
        SERVICE,
        approve,
        command,
        create_fixture_app,
        enable_module,
        human_client,
        ref,
    )
    from test_sales_source_preparation import _headers, sales_setup

    from kordena_fiscal.persistence.sqlite import SqliteFiscalDatabase
    from kordena_fiscal.runtime.sales_governance import CONTRACT
    from kordena_fiscal.security.human_identity import PortalRole


    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("use a non-privileged loopback port")
    if args.output.exists() or args.output.is_symlink():
        parser.error("fixture output must be a new file")
    # No inherited production adapters, endpoints or credentials.
    for name in tuple(os.environ):
        if name.startswith("NFCORE_"):
            del os.environ[name]
    secret = secrets.token_urlsafe(48)
    with tempfile.TemporaryDirectory(prefix="nfcore-governed-synthetic-") as directory:
        root = Path(directory)
        db = SqliteFiscalDatabase(root / "fixture.sqlite")
        db.initialize()
        with MonkeyPatch.context() as patch:
            _, _, body, policies, _calls, _root = sales_setup.__wrapped__(
                db, mapping.__wrapped__(), signing_material.__wrapped__(), root, patch,
            )
            enable_module(db)
            world = create_fixture_app(db, secret=secret)
            web = TestClient(world[0], base_url="https://nfcore.test")
            reviewer = human_client(world, PortalRole.ACCOUNTANT)

            def seed(proposal, key):
                response = web.post(PROPOSE, json=proposal, headers=_headers(
                    key, Authorization="Bearer " + secret,
                ))
                response.raise_for_status()
                return ref(approve(reviewer, proposal, response.json(), "approve-" + key))

            product = seed(command("product", "fixture-product", {
                "product_id": "p1", "profile_version": 1,
            }), "product")
            recipient = seed(command("recipient", "fixture-recipient", RECIPIENT), "recipient")
            service = seed(command("service", "fixture-service", SERVICE), "service")
            review = command("review", body["source"]["snapshot_id"], {
                "source": body["source"], "document_kind": "nfce", "issued_at": body["issued_at"],
                "jurisdiction": body["jurisdiction"], "policy_sha256": policies["nfce"],
                "recipient_ref": recipient,
                "lines": [{k: v for k, v in body["items"][0].items() if k != "product_id"}
                          | {"ref": product}],
                "payments": body["payments"], "change_amount": "0.00",
            })
            approved = seed(review, "review")
            material = {
                "synthetic": True, "base_url": f"http://127.0.0.1:{args.port}",
                "headers": _headers("fixture-prepare", Authorization="Bearer " + secret),
                "path": PREPARE, "request": {
                    "contract_version": CONTRACT, "source": body["source"], "review": approved,
                },
                "recipient": recipient, "product": product, "service": service,
                "policy_sha256": policies["nfce"],
            }
            fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(material, stream, indent=2)
            try:
                uvicorn.run(world[0], host="127.0.0.1", port=args.port, access_log=False)
            finally:
                args.output.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
