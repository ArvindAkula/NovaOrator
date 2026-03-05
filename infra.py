#!/usr/bin/env python3
"""NovaOrator infrastructure management script.

Deploy, tear down, inspect, and cost-manage the full AWS stack via
CloudFormation / SAM.

Usage:
    python infra.py up --env dev
    python infra.py down --env dev
    python infra.py status --env dev
    python infra.py stop-compute --env dev
"""

from __future__ import annotations

import argparse
import sys

import boto3
from botocore.exceptions import ClientError

TEMPLATE_FILE = "template.yaml"
PROJECT_TAG = "nova-orator"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _stack_name(env: str) -> str:
    return f"nova-orator-{env}"


def _tags(env: str) -> list[dict[str, str]]:
    return [
        {"Key": "project", "Value": PROJECT_TAG},
        {"Key": "env", "Value": env},
    ]


def _read_template() -> str:
    try:
        with open(TEMPLATE_FILE, "r") as fh:
            return fh.read()
    except FileNotFoundError:
        print(f"Error: template file '{TEMPLATE_FILE}' not found.")
        sys.exit(1)


def _stack_exists(cf_client, stack_name: str) -> bool:
    """Return True if the stack exists and is not in a DELETED state."""
    try:
        resp = cf_client.describe_stacks(StackName=stack_name)
        status = resp["Stacks"][0]["StackStatus"]
        return "DELETE_COMPLETE" not in status
    except ClientError as exc:
        if "does not exist" in str(exc):
            return False
        raise


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_up(env: str) -> None:
    """Deploy (create or update) the CloudFormation stack."""
    cf = boto3.client("cloudformation")
    stack = _stack_name(env)
    template_body = _read_template()

    params = dict(
        StackName=stack,
        TemplateBody=template_body,
        Tags=_tags(env),
        Capabilities=["CAPABILITY_IAM", "CAPABILITY_NAMED_IAM", "CAPABILITY_AUTO_EXPAND"],
        Parameters=[
            {"ParameterKey": "Environment", "ParameterValue": env},
        ],
    )

    if _stack_exists(cf, stack):
        print(f"Updating stack '{stack}' ...")
        try:
            cf.update_stack(**params)
        except ClientError as exc:
            if "No updates are to be performed" in str(exc):
                print("Stack is already up-to-date.")
                return
            raise
        waiter = cf.get_waiter("stack_update_complete")
    else:
        print(f"Creating stack '{stack}' ...")
        cf.create_stack(**params)
        waiter = cf.get_waiter("stack_create_complete")

    print("Waiting for stack operation to complete ...")
    waiter.wait(StackName=stack, WaiterConfig={"Delay": 10, "MaxAttempts": 120})
    print(f"Stack '{stack}' deployed successfully.")


def cmd_down(env: str) -> None:
    """Delete the CloudFormation stack."""
    cf = boto3.client("cloudformation")
    stack = _stack_name(env)

    if not _stack_exists(cf, stack):
        print(f"Stack '{stack}' does not exist. Nothing to tear down.")
        return

    print(f"Deleting stack '{stack}' ...")
    cf.delete_stack(StackName=stack)

    waiter = cf.get_waiter("stack_delete_complete")
    print("Waiting for stack deletion to complete ...")
    waiter.wait(StackName=stack, WaiterConfig={"Delay": 10, "MaxAttempts": 120})
    print(f"Stack '{stack}' deleted successfully.")


def cmd_status(env: str) -> None:
    """Print the status of the stack and its resources."""
    cf = boto3.client("cloudformation")
    stack = _stack_name(env)

    if not _stack_exists(cf, stack):
        print(f"Stack '{stack}' does not exist.")
        return

    resp = cf.describe_stacks(StackName=stack)
    stack_info = resp["Stacks"][0]
    print(f"Stack:  {stack}")
    print(f"Status: {stack_info['StackStatus']}")
    if stack_info.get("StackStatusReason"):
        print(f"Reason: {stack_info['StackStatusReason']}")
    print()

    resources = cf.list_stack_resources(StackName=stack)
    print(f"{'Logical ID':<40} {'Type':<45} {'Status'}")
    print("-" * 120)
    for r in resources["StackResourceSummaries"]:
        print(f"{r['LogicalResourceId']:<40} {r['ResourceType']:<45} {r['ResourceStatus']}")


def cmd_stop_compute(env: str) -> None:
    """Set ECS Fargate service desired count to 0 to stop idle costs."""
    cf = boto3.client("cloudformation")
    ecs = boto3.client("ecs")
    stack = _stack_name(env)

    if not _stack_exists(cf, stack):
        print(f"Stack '{stack}' does not exist.")
        return

    # Find ECS cluster and service from stack resources
    resources = cf.list_stack_resources(StackName=stack)
    cluster_id = None
    service_ids: list[str] = []

    for r in resources["StackResourceSummaries"]:
        if r["ResourceType"] == "AWS::ECS::Cluster":
            cluster_id = r["PhysicalResourceId"]
        elif r["ResourceType"] == "AWS::ECS::Service":
            service_ids.append(r["PhysicalResourceId"])

    if not cluster_id:
        print("No ECS cluster found in stack resources.")
        return

    if not service_ids:
        print("No ECS services found in stack resources.")
        return

    for svc in service_ids:
        print(f"Setting desired count to 0 for service '{svc}' ...")
        ecs.update_service(
            cluster=cluster_id,
            service=svc,
            desiredCount=0,
        )
        print(f"Service '{svc}' desired count set to 0.")

    print("Compute stopped. Data services (DynamoDB, S3) remain active.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

COMMANDS = {
    "up": cmd_up,
    "down": cmd_down,
    "status": cmd_status,
    "stop-compute": cmd_stop_compute,
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="NovaOrator infrastructure management",
    )
    parser.add_argument(
        "command",
        choices=COMMANDS.keys(),
        help="Action to perform",
    )
    parser.add_argument(
        "--env",
        choices=["dev", "staging", "prod"],
        required=True,
        help="Target environment",
    )
    args = parser.parse_args()
    COMMANDS[args.command](args.env)


if __name__ == "__main__":
    main()
