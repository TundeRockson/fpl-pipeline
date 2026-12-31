"""Turn off billing for the project once its budget is passed.

Cloud Billing sends a budget message to Pub/Sub several times a day. If the cost so far this month is over
the budget, this unlinks the project's billing account, which stops every paid service in it.
"""

import base64
import json
import os

import functions_framework
from google.cloud import billing_v1

PROJECT_ID = os.environ.get("TARGET_PROJECT", "fpl-pipeline-519400")


def over_budget(message):
    return message["costAmount"] > message["budgetAmount"]


@functions_framework.cloud_event
def stop_billing(cloud_event):
    message = json.loads(base64.b64decode(cloud_event.data["message"]["data"]))
    cost, budget = message["costAmount"], message["budgetAmount"]
    if not over_budget(message):
        print(f"${cost:.2f} of ${budget:.2f} spent this month, billing stays on")
        return

    client = billing_v1.CloudBillingClient()
    name = f"projects/{PROJECT_ID}"
    if not client.get_project_billing_info(name=name).billing_enabled:
        print("billing is already off")
        return
    client.update_project_billing_info(
        name=name, project_billing_info=billing_v1.ProjectBillingInfo(billing_account_name=""))
    print(f"${cost:.2f} passed the ${budget:.2f} budget, billing turned off for {PROJECT_ID}")
