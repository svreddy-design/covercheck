# Cloud Run Deployment

Run `./infra/cloud-run/deploy.sh` with these env vars set:
- FIRESTORE_PROJECT_ID
- LIVEKIT_URL (your LiveKit Cloud or self-hosted URL)
- LIVEKIT_API_KEY / LIVEKIT_API_SECRET
- GOOGLE_API_KEY

## Cloud Run + LiveKit WebSocket Fix
Set --min-instances=1 and --timeout=3600 to prevent the known LiveKit WebSocket
timeout issue (livekit/agents#1692) where agents drop after ~4 minutes on Cloud Run.
