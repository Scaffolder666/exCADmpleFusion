#!/bin/sh
# Build and deploy the replay service to Cloud Run in one step, from Cloud Shell
# (after git pull) or from Cloud Build on each push (cloudbuild.yaml). The deploy
# settings live here only, so both ways deploy the same service. GEMINI_API_KEY is set once in
# the Cloud Run console and stays (--update-env-vars keeps what is not named here).
set -e
cd "$(dirname "$0")"
./prepare_image.sh
gcloud run deploy excadmple-replay --source . --region us-central1 --quiet \
  --memory 8Gi --cpu 4 --timeout 3600 --concurrency 4 --max-instances 2 --session-affinity \
  --allow-unauthenticated --update-env-vars ALLOWED_ORIGINS=https://excadmplefusion.vercel.app
