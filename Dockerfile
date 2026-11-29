FROM python:3.12-slim
WORKDIR /opt/studio
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 --create-home studio && mkdir -p /var/lib/studio && chown studio /var/lib/studio
COPY server/ ./server/
COPY Dockerfile .dockerignore docker-compose.yml .env.example README.md THIRD-PARTY.md ./distribution/
COPY deploy/ ./distribution/deploy/
COPY licenses/ ./distribution/licenses/
COPY docs/ ./distribution/docs/
COPY tools/ ./distribution/tools/
USER studio
ENV PYTHONUNBUFFERED=1 STUDIO_DATA=/var/lib/studio STUDIO_BUILDS=/opt/studio/games
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--timeout", "90", "server.app:app"]
