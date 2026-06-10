#!/bin/bash
set -e

cd /home/ubuntu/cognify

echo "==> Pulling latest changes"
git pull origin main

echo "==> Rebuilding and restarting containers"
docker compose -f docker-compose.prod.yml up -d --build

echo "==> Done"
docker compose -f docker-compose.prod.yml ps
