#!/usr/bin/env bash
# One-time setup, run in Cloud Shell: when the project's budget is passed, billing is unlinked from the project.
set -euo pipefail

PROJECT=fpl-pipeline-519400
BILLING_ACCOUNT=01F556-D87FC8-600F90
REGION=us-central1
TOPIC=billing-alerts
SA=billing-shutoff
SA_EMAIL="$SA@$PROJECT.iam.gserviceaccount.com"
HERE="$(cd "$(dirname "$0")/.." && pwd)"

gcloud config set project "$PROJECT"
gcloud services enable pubsub.googleapis.com cloudfunctions.googleapis.com run.googleapis.com \
  cloudbuild.googleapis.com artifactregistry.googleapis.com eventarc.googleapis.com \
  cloudbilling.googleapis.com billingbudgets.googleapis.com

gcloud pubsub topics describe "$TOPIC" >/dev/null 2>&1 || gcloud pubsub topics create "$TOPIC"
gcloud iam service-accounts describe "$SA_EMAIL" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA" --display-name="Turns off billing when the budget is passed"

# unlinking billing needs the project billing manager role; the trigger needs to call the function
for role in roles/billing.projectManager roles/run.invoker roles/eventarc.eventReceiver; do
  gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$SA_EMAIL" \
    --role="$role" --condition=None --quiet >/dev/null
done

# the function is built by the default compute service account on newer projects
NUMBER="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')"
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="serviceAccount:$NUMBER-compute@developer.gserviceaccount.com" \
  --role=roles/cloudbuild.builds.builder --condition=None --quiet >/dev/null

gcloud functions deploy billing-shutoff --gen2 --runtime=python312 --region="$REGION" \
  --source="$HERE/billing_shutoff" --entry-point=stop_billing --trigger-topic="$TOPIC" \
  --service-account="$SA_EMAIL" --trigger-service-account="$SA_EMAIL" \
  --set-env-vars="TARGET_PROJECT=$PROJECT" --max-instances=1 --memory=256Mi --quiet

BUDGET="$(gcloud billing budgets list --billing-account="$BILLING_ACCOUNT" --format='value(name)' | head -1)"
gcloud billing budgets update "$BUDGET" --billing-account="$BILLING_ACCOUNT" \
  --notifications-rule-pubsub-topic="projects/$PROJECT/topics/$TOPIC"
gcloud billing budgets describe "$BUDGET" --billing-account="$BILLING_ACCOUNT" \
  --format='yaml(displayName,amount,budgetFilter,notificationsRule)'
echo "Billing shutoff is set up."
