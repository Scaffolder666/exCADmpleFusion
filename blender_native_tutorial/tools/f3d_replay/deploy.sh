#!/bin/sh
# Build and deploy the replay service to Cloud Run in one step, from Cloud Shell
# (after git pull) or from Cloud Build on each push (cloudbuild.yaml). The deploy
# settings live here only, so both ways deploy the same service.
set -e
cd "$(dirname "$0")"
./prepare_image.sh
# One instance only: a page that lost the connection must come back to the one that knows its job (server.py JOBS).
# One model is worked out at a time (HEAVY); the other requests are pages that wait, and short ones.
gcloud run deploy excadmple-replay --source . --region us-central1 --quiet \
  --memory 8Gi --cpu 4 --timeout 3600 --concurrency 20 --max-instances 1 --session-affinity --execution-environment gen2 \
  --allow-unauthenticated --update-env-vars ALLOWED_ORIGINS=https://excadmplefusion.vercel.app
