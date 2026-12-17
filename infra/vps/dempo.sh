#!/bin/sh
# docker compose with the production file and settings, so the commands stay short:
#   sh dempo.sh up -d --build  |  sh dempo.sh ps  |  sh dempo.sh logs -f backend
cd "$(dirname "$0")"
exec docker compose --env-file .env.prod -f docker-compose.prod.yml "$@"
