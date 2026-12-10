# Ét backendimage bruges af både API, mailworker og migration (samme kode, forskellige kommandoer).
# Byggekontekst: repoets rod (se compose.yaml).
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/app ./app
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# Testværktøj: samme kode + testpakker + Chromium til Playwright.
FROM runtime AS test
USER root
COPY backend/requirements-test.lock ./
# libatomic1: krævet af Playwrights medfølgende Node på slim-imaget (fx arm64).
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir -r requirements-test.lock \
 && python -m playwright install --with-deps chromium
COPY pytest.ini ./
COPY tests ./tests
COPY specs/001-danhostel-gruppeforespoergsler/contracts ./specs/001-danhostel-gruppeforespoergsler/contracts
COPY infra/greenmail/mailboxes.txt ./infra/greenmail/mailboxes.txt
ENV PYTHONPATH=/app
CMD ["pytest", "tests"]
