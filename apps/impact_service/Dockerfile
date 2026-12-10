# syntax=docker/dockerfile:1
FROM python:3.10-slim

# git is the only extra system dependency: the impact worker mirrors and
# reads repositories with it. Repository code is only ever *read* from the
# object database (never checked out or executed).
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY apps/api/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY apps/api ./apps/api
COPY apps/impact_service ./apps/impact_service
COPY config ./config

RUN touch apps/__init__.py

# Unprivileged runtime user; owns the mirror cache directory.
RUN useradd --create-home --uid 10001 redline \
    && mkdir -p /var/lib/redline/impact-repos \
    && chown -R redline /var/lib/redline
USER redline
ENV IMPACT_REPO_CACHE_DIR=/var/lib/redline/impact-repos

EXPOSE 8004
CMD ["uvicorn", "apps.impact_service.main:app", "--host", "0.0.0.0", "--port", "8004"]
