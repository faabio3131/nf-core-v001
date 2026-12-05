# RTC-RFB-05: official calculator database (SQLite) generated from the pinned
# Receita Federal regime-regular repository (Flyway scripts live there, ADR009).
# Both calculators (Simples Nacional and Regime Regular) read this same file.
# Build:  docker build --output type=local,dest=<host-db-dir> deploy/rfb/database
FROM maven:3.9-eclipse-temurin-25 AS build
ARG RFB_REPO=https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git
ARG RFB_COMMIT=f1eebd7ce3157423b1a6aaca7dc1d6c3395452c4
ARG RFB_DB_VERSION=V0073
WORKDIR /src
RUN git init -q . \
 && git remote add origin "$RFB_REPO" \
 && git fetch -q --depth 1 origin "$RFB_COMMIT" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$RFB_COMMIT" \
 && mkdir -p calculadora/db \
 && mvn -q -B flyway:migrate -Dflyway.configFiles=./flyway/flyway-pro.conf --errors \
 && cp calculadora/db/calculadora-pro.db /calculadora-pro.db

# Verify the generated file with Python's bundled SQLite, without depending on
# Ubuntu APT mirrors. Preserve both mandatory checks and the exported SHA-256.
FROM python:3.11-slim AS verify
ARG RFB_DB_VERSION=V0073
COPY --from=build /calculadora-pro.db /calculadora-pro.db
RUN python -I -c 'import hashlib, pathlib, sqlite3, sys; \
    path = pathlib.Path("/calculadora-pro.db"); \
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True); \
    failures = db.execute("select count(*) from flyway_schema_history where success = 0").fetchone(); \
    version = db.execute("select VRBD_VERSAO_BASE_DADO from VERSAO_BASE_DADO order by VRBD_ID desc limit 1").fetchone(); \
    db.close(); \
    assert failures == (0,), f"Failed Flyway migrations: {failures}"; \
    assert version == (sys.argv[1],), f"Unexpected RFB DB version: {version}"; \
    digest = hashlib.sha256(path.read_bytes()).hexdigest(); \
    pathlib.Path("/calculadora-pro.db.sha256").write_text(digest + "  /calculadora-pro.db\n", encoding="ascii")' "$RFB_DB_VERSION"

FROM scratch
COPY --from=verify /calculadora-pro.db /calculadora-pro.db
COPY --from=verify /calculadora-pro.db.sha256 /calculadora-pro.db.sha256
