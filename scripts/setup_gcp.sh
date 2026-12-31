#!/usr/bin/env bash
# One-time Google Cloud setup for fpl-pipeline. Run in Cloud Shell after creating the project
# and linking billing. Lets GitHub Actions on this repo's main branch use BigQuery with no stored key.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?set PROJECT_ID first, e.g. export PROJECT_ID=fpl-pipeline-123456}"
REPO="TundeRockson/fpl-pipeline"
GITHUB_OWNER_ID="45318940"
SA_NAME="fpl-pipeline"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "$PROJECT_ID"
gcloud services enable bigquery.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com

# the identity the pipeline runs as: load data, run queries, create its own datasets
gcloud iam service-accounts create "$SA_NAME" --display-name="fpl-pipeline (GitHub Actions)" || true
for role in roles/bigquery.dataEditor roles/bigquery.jobUser; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:${SA_EMAIL}" \
    --role="$role" --condition=None --quiet >/dev/null
done

# trust GitHub's identity tokens, but only from this repo's main branch
gcloud iam workload-identity-pools create github --location=global \
  --display-name="GitHub Actions" || true
gcloud iam workload-identity-pools providers create-oidc fpl-pipeline \
  --location=global --workload-identity-pool=github \
  --display-name="fpl-pipeline main branch" \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository_owner_id == '${GITHUB_OWNER_ID}' && assertion.repository == '${REPO}' && assertion.ref == 'refs/heads/main'" \
  || true

POOL="$(gcloud iam workload-identity-pools describe github --location=global --format='value(name)')"
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" \
  --role="roles/iam.workloadIdentityUser" \
  --member="principalSet://iam.googleapis.com/${POOL}/attribute.repository/${REPO}" --quiet >/dev/null

PROVIDER="$(gcloud iam workload-identity-pools providers describe fpl-pipeline \
  --location=global --workload-identity-pool=github --format='value(name)')"

echo
echo "Done. Send these two lines back:"
echo "workload_identity_provider: ${PROVIDER}"
echo "service_account: ${SA_EMAIL}"
