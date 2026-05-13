#!/bin/bash
set -e

PROJECT_ID="${FIRESTORE_PROJECT_ID:?Need FIRESTORE_PROJECT_ID}"
REGION="us-central1"

echo "Deploying API to Cloud Run..."
gcloud run deploy covercheck-api \
  --source ./api \
  --region "$REGION" \
  --allow-unauthenticated \
  --set-env-vars "FIRESTORE_PROJECT_ID=$PROJECT_ID,LIVEKIT_URL=$LIVEKIT_URL,LIVEKIT_API_KEY=$LIVEKIT_API_KEY,LIVEKIT_API_SECRET=$LIVEKIT_API_SECRET,GOOGLE_API_KEY=$GOOGLE_API_KEY" \
  --min-instances 1

echo "Deploying Agent to Cloud Run..."
gcloud run deploy covercheck-agent \
  --source ./agent \
  --region "$REGION" \
  --allow-unauthenticated \
  --set-env-vars "LIVEKIT_URL=$LIVEKIT_URL,LIVEKIT_API_KEY=$LIVEKIT_API_KEY,LIVEKIT_API_SECRET=$LIVEKIT_API_SECRET,GOOGLE_API_KEY=$GOOGLE_API_KEY,FIRESTORE_PROJECT_ID=$PROJECT_ID" \
  --min-instances 1 \
  --timeout 3600 \
  --concurrency 10

# Get the API URL from the just-deployed service for frontend build arg
API_URL=$(gcloud run services describe covercheck-api --region "$REGION" --format 'value(status.url)')

echo "Deploying Frontend to Cloud Run..."
gcloud run deploy covercheck-frontend \
  --source ./frontend \
  --region "$REGION" \
  --allow-unauthenticated \
  --build-env-vars "VITE_API_URL=$API_URL,VITE_LIVEKIT_URL=$LIVEKIT_URL"

echo "Done! API: $API_URL"
