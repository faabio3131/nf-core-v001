#!/usr/bin/env python3
"""NFCore V1 R1: plano (e, so com autorizacao, criacao) dos monitores externos gratuitos.

Padrao: ``plan`` valida a especificacao contra os limites do plano gratuito do Better Stack
e mostra o que seria criado. Nao faz rede.

``apply`` cria no Better Stack os monitores e heartbeats que ainda nao existirem. Exige ao
mesmo tempo: ``--owner-authorized``, ``NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED=yes`` e
``BETTERSTACK_API_TOKEN``. As URLs dos heartbeats (que funcionam como senha) sao gravadas so
em ``--heartbeat-env-out`` com permissao 0600, nunca na saida.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

API = "https://incidents.betterstack.com"
MONITORS_PATH = "/api/v6/monitors"
HEARTBEATS_PATH = "/api/v5/heartbeats"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPEC = ROOT / "deploy/monitoring/nfcore-external-monitors.json"
CHECK_FREQUENCIES = {180, 300, 600, 900, 1800}  # 30-120 s nao entram no plano gratuito
EXPIRATION_DAYS = {1, 2, 3, 7, 14, 30, 60}
MONITOR_FIELDS = (
    "pronounceable_name", "url", "monitor_type", "check_frequency", "request_timeout",
    "confirmation_period", "verify_ssl", "ssl_expiration", "domain_expiration", "email",
)

Transport = Callable[[str, str, Mapping[str, Any] | None, str], dict[str, Any]]


class SpecError(ValueError):
    pass


def load_spec(path: Path) -> dict[str, Any]:
    spec: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    validate_spec(spec)
    return spec


def validate_spec(spec: Mapping[str, Any]) -> None:
    monitors = list(spec.get("monitors", []))
    heartbeats = list(spec.get("heartbeats", []))
    limit = int(spec.get("free_plan_limits", {}).get("monitors_and_heartbeats", 10))
    if len(monitors) + len(heartbeats) > limit:
        raise SpecError(f"excede o plano gratuito: {len(monitors) + len(heartbeats)} > {limit}")
    keys = [item.get("key") for item in monitors + heartbeats]
    if len(set(keys)) != len(keys) or not all(keys):
        raise SpecError("chaves ausentes ou repetidas")
    for monitor in monitors:
        url = str(monitor.get("url", ""))
        if not url.startswith("https://"):
            raise SpecError(f"monitor sem https: {monitor['key']}")
        if monitor.get("check_frequency") not in CHECK_FREQUENCIES:
            raise SpecError(f"check_frequency fora do plano gratuito: {monitor['key']}")
        for field in ("ssl_expiration", "domain_expiration"):
            if monitor.get(field) not in EXPIRATION_DAYS:
                raise SpecError(f"{field} invalido: {monitor['key']}")
        if monitor.get("verify_ssl") is not True:
            raise SpecError(f"verify_ssl precisa ser true: {monitor['key']}")
    envs = [hb.get("env", "") for hb in heartbeats]
    if len(set(envs)) != len(envs) or not all(e.startswith("NFCORE_HEARTBEAT_") for e in envs):
        raise SpecError("variaveis de heartbeat invalidas")
    for hb in heartbeats:
        if not (30 <= int(hb.get("period", 0)) < 365 * 86400) or int(hb.get("grace", -1)) < 0:
            raise SpecError(f"period/grace invalidos: {hb['key']}")


def plan_lines(spec: Mapping[str, Any]) -> list[str]:
    lines = [f"Plano gratuito: {len(spec['monitors']) + len(spec['heartbeats'])} de "
             f"{spec['free_plan_limits']['monitors_and_heartbeats']} itens"]
    for m in spec["monitors"]:
        lines.append(f"monitor {m['key']}: {m['url']} a cada {m['check_frequency']}s, "
                     f"alerta TLS {m['ssl_expiration']} dias antes")
    for hb in spec["heartbeats"]:
        lines.append(f"heartbeat {hb['key']}: periodo {hb['period']}s + tolerancia "
                     f"{hb['grace']}s -> {hb['env']}")
    lines.append("Nada foi criado (somente plano).")
    return lines


def default_transport(method: str, path: str, body: Mapping[str, Any] | None,
                      token: str) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - https fixo
        result: dict[str, Any] = json.load(response)
        return result


def _existing(transport: Transport, path: str, field: str, token: str) -> dict[str, Any]:
    found: dict[str, Any] = {}
    page = 1
    while True:
        result = transport("GET", f"{path}?page={page}&per_page=250", None, token)
        for item in result.get("data", []):
            attrs = item.get("attributes", {})
            found[str(attrs.get(field))] = attrs
        if not result.get("pagination", {}).get("next"):
            return found
        page += 1


def apply(spec: Mapping[str, Any], token: str, env_out: Path,
          transport: Transport = default_transport) -> list[str]:
    lines: list[str] = []
    monitors = _existing(transport, MONITORS_PATH, "url", token)
    for m in spec["monitors"]:
        if m["url"] in monitors:
            lines.append(f"monitor {m['key']}: ja existe")
            continue
        transport("POST", MONITORS_PATH, {k: m[k] for k in MONITOR_FIELDS}, token)
        lines.append(f"monitor {m['key']}: criado")
    heartbeats = _existing(transport, HEARTBEATS_PATH, "name", token)
    urls: dict[str, str] = {}
    for hb in spec["heartbeats"]:
        attrs = heartbeats.get(hb["name"])
        if attrs is None:
            body = {"name": hb["name"], "period": hb["period"], "grace": hb["grace"],
                    "email": hb["email"]}
            attrs = transport("POST", HEARTBEATS_PATH, body, token).get("data", {}).get(
                "attributes", {})
            lines.append(f"heartbeat {hb['key']}: criado")
        else:
            lines.append(f"heartbeat {hb['key']}: ja existe")
        url = str(attrs.get("url", ""))
        if url.startswith("https://"):
            urls[hb["env"]] = url
    env_out.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(env_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("# Gerado por scripts/ops/betterstack_monitors.py apply. Segredo: 0600.\n")
        for env, url in sorted(urls.items()):
            handle.write(f"{env}={url}\n")
    os.chmod(env_out, 0o600)
    lines.append(f"{len(urls)} URL(s) de heartbeat gravadas em arquivo 0600 (nao exibidas)")
    return lines


def main(argv: Sequence[str] | None = None, *, env: Mapping[str, str] | None = None,
         transport: Transport = default_transport) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("plan", "apply"), nargs="?", default="plan")
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--owner-authorized", action="store_true")
    parser.add_argument("--heartbeat-env-out", type=Path,
                        default=Path("/etc/nfcore/r1-heartbeats.env"))
    args = parser.parse_args(argv)
    environment = os.environ if env is None else env
    try:
        spec = load_spec(args.spec)
    except (OSError, ValueError) as exc:
        print(f"ESPECIFICACAO_INVALIDA: {exc}", file=sys.stderr)
        return 2
    if args.command == "plan":
        print("\n".join(plan_lines(spec)))
        return 0
    token = environment.get("BETTERSTACK_API_TOKEN", "")
    if not (args.owner_authorized
            and environment.get("NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED") == "yes" and token):
        print("BLOQUEADO: apply exige --owner-authorized, "
              "NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED=yes e BETTERSTACK_API_TOKEN "
              "(autorizacao especifica do proprietario).", file=sys.stderr)
        return 3
    print("\n".join(apply(spec, token, args.heartbeat_env_out, transport)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
