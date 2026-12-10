#!/bin/sh
# Idempotent VM preparation, run with sudo by the deploy workflow before every
# deploy. A fresh Ubuntu VM needs nothing pre-installed: the first deploy sets it up.
set -e

# Docker Engine + Compose plugin
if ! command -v docker >/dev/null 2>&1; then
  echo "==> Installing Docker"
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker >/dev/null 2>&1 || true

# 4 GiB swap: the 4 GiB VM runs ~12 containers; swap absorbs startup spikes
# (ClickHouse + Redpanda + 5 Python processes importing google-genai at once).
if ! swapon --show | grep -q /swapfile; then
  echo "==> Creating 4G swapfile"
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# Reclaim disk from old image tags (keeps anything used by a running container).
docker image prune -af --filter "until=72h" >/dev/null 2>&1 || true

echo "==> VM ready: $(docker --version)"
