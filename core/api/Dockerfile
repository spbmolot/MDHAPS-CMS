# Build from the repository root with -f core/api/Dockerfile.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ENVIRONMENT=production API_PORT=8000 API_WORKERS=1
WORKDIR /app/core/api
COPY core/api/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN useradd --no-create-home --uid 1000 mdhaps && \
    install -d -o mdhaps -g mdhaps /app/config /app/content/uploads /app/backups /app/data
COPY themes/default/theme.json /app/themes/default/
COPY themes/studio/theme.json /app/themes/studio/
COPY core/api/app app
COPY core/api/scripts scripts
COPY core/api/alembic alembic
COPY core/api/alembic.ini core/api/gunicorn.conf.py core/api/start.sh core/api/healthcheck.sh ./
USER mdhaps
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["bash", "healthcheck.sh"]
CMD ["bash", "start.sh"]
