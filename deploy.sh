#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# NanoHab Rounds — deploy template for Google Cloud Run (asia-southeast1).
#
# This is a MORNING ONE-LINER for the human: it needs YOUR gcloud auth and a
# real database. It is intentionally NOT run by the overnight build. Review the
# variables, authenticate (`gcloud auth login`), then run `./deploy.sh`.
#
# Prereqs:
#   * gcloud CLI authenticated; project set.
#   * A Postgres reachable from Cloud Run (Cloud SQL or Supabase). Do NOT point
#     this at any database you haven't intentionally provisioned for Rounds.
# ---------------------------------------------------------------------------
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-your-gcp-project}"
REGION="${REGION:-asia-southeast1}"
SERVICE="${SERVICE:-nanohab-rounds}"
IMAGE="${IMAGE:-${REGION}-docker.pkg.dev/${PROJECT_ID}/rounds/${SERVICE}:latest}"

# Secrets — supply at deploy time; never bake into the image.
#   DATABASE_URL          your provisioned Postgres (apply db/migrations first)
#   ANTHROPIC_API_KEY     optional; omit to run the credential-free mock
#   AZURE_SPEECH_KEY/REGION optional; for real TTS visemes
: "${DATABASE_URL:?set DATABASE_URL to your provisioned Postgres}"

echo "==> Building image $IMAGE"
gcloud builds submit --tag "$IMAGE" --project "$PROJECT_ID"

echo "==> Deploying $SERVICE to Cloud Run ($REGION)"
gcloud run deploy "$SERVICE" \
  --image "$IMAGE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --platform managed \
  --allow-unauthenticated \
  --port 8000 \
  --set-env-vars "DATABASE_URL=${DATABASE_URL}" \
  --set-env-vars "LLM_PROVIDER=${LLM_PROVIDER:-mock}" \
  --set-env-vars "SPEECH_PROVIDER=${SPEECH_PROVIDER:-mock}" \
  ${ANTHROPIC_API_KEY:+--set-env-vars "ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}"} \
  ${AZURE_SPEECH_KEY:+--set-env-vars "AZURE_SPEECH_KEY=${AZURE_SPEECH_KEY},AZURE_SPEECH_REGION=${AZURE_SPEECH_REGION}"}

echo "==> Done. Open the service URL printed above."
echo "    Reminder: HK-D12-01 ships as DRAFT. It cannot be published until"
echo "    Dr Wang signs it off (svc_record_signoff) and SC-3 is ruled."
