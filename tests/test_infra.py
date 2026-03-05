"""Tests for infra.py CLI and helper functions."""

import subprocess
import sys
from unittest.mock import MagicMock, patch

import pytest

# Import the module under test
sys.path.insert(0, ".")
import infra


# ---------------------------------------------------------------------------
# Helper function tests
# ---------------------------------------------------------------------------

class TestStackName:
    def test_dev(self):
        assert infra._stack_name("dev") == "nova-orator-dev"

    def test_staging(self):
        assert infra._stack_name("staging") == "nova-orator-staging"

    def test_prod(self):
        assert infra._stack_name("prod") == "nova-orator-prod"


class TestTags:
    def test_contains_project_and_env(self):
        tags = infra._tags("dev")
        assert {"Key": "project", "Value": "nova-orator"} in tags
        assert {"Key": "env", "Value": "dev"} in tags

    def test_tag_count(self):
        assert len(infra._tags("staging")) == 2


class TestReadTemplate:
    def test_missing_template_exits(self, tmp_path, monkeypatch):
        monkeypatch.setattr(infra, "TEMPLATE_FILE", str(tmp_path / "missing.yaml"))
        with pytest.raises(SystemExit):
            infra._read_template()

    def test_reads_existing_template(self, tmp_path, monkeypatch):
        tpl = tmp_path / "template.yaml"
        tpl.write_text("AWSTemplateFormatVersion: '2010-09-09'")
        monkeypatch.setattr(infra, "TEMPLATE_FILE", str(tpl))
        assert "AWSTemplateFormatVersion" in infra._read_template()


class TestStackExists:
    def test_returns_true_when_stack_active(self):
        cf = MagicMock()
        cf.describe_stacks.return_value = {
            "Stacks": [{"StackStatus": "CREATE_COMPLETE"}]
        }
        assert infra._stack_exists(cf, "test-stack") is True

    def test_returns_false_when_delete_complete(self):
        cf = MagicMock()
        cf.describe_stacks.return_value = {
            "Stacks": [{"StackStatus": "DELETE_COMPLETE"}]
        }
        assert infra._stack_exists(cf, "test-stack") is False

    def test_returns_false_when_not_found(self):
        from botocore.exceptions import ClientError

        cf = MagicMock()
        cf.describe_stacks.side_effect = ClientError(
            {"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}},
            "DescribeStacks",
        )
        assert infra._stack_exists(cf, "test-stack") is False


# ---------------------------------------------------------------------------
# CLI argument parsing tests
# ---------------------------------------------------------------------------

class TestCLI:
    def test_help_exits_zero(self):
        result = subprocess.run(
            [sys.executable, "infra.py", "--help"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "up" in result.stdout
        assert "down" in result.stdout
        assert "status" in result.stdout
        assert "stop-compute" in result.stdout

    def test_missing_env_fails(self):
        result = subprocess.run(
            [sys.executable, "infra.py", "up"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0

    def test_invalid_command_fails(self):
        result = subprocess.run(
            [sys.executable, "infra.py", "destroy", "--env", "dev"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0

    def test_invalid_env_fails(self):
        result = subprocess.run(
            [sys.executable, "infra.py", "up", "--env", "local"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0


# ---------------------------------------------------------------------------
# Command function tests (mocked boto3)
# ---------------------------------------------------------------------------

class TestCmdDown:
    @patch("infra.boto3")
    def test_down_nonexistent_stack(self, mock_boto3, capsys):
        from botocore.exceptions import ClientError

        cf = MagicMock()
        cf.describe_stacks.side_effect = ClientError(
            {"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}},
            "DescribeStacks",
        )
        mock_boto3.client.return_value = cf

        infra.cmd_down("dev")
        captured = capsys.readouterr()
        assert "does not exist" in captured.out


class TestCmdStatus:
    @patch("infra.boto3")
    def test_status_nonexistent_stack(self, mock_boto3, capsys):
        from botocore.exceptions import ClientError

        cf = MagicMock()
        cf.describe_stacks.side_effect = ClientError(
            {"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}},
            "DescribeStacks",
        )
        mock_boto3.client.return_value = cf

        infra.cmd_status("dev")
        captured = capsys.readouterr()
        assert "does not exist" in captured.out


class TestCmdStopCompute:
    @patch("infra.boto3")
    def test_stop_compute_nonexistent_stack(self, mock_boto3, capsys):
        from botocore.exceptions import ClientError

        cf = MagicMock()
        cf.describe_stacks.side_effect = ClientError(
            {"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}},
            "DescribeStacks",
        )
        mock_boto3.client.return_value = cf

        infra.cmd_stop_compute("dev")
        captured = capsys.readouterr()
        assert "does not exist" in captured.out

    @patch("infra.boto3")
    def test_stop_compute_updates_ecs_services(self, mock_boto3, capsys):
        cf = MagicMock()
        ecs = MagicMock()

        def client_factory(service):
            return cf if service == "cloudformation" else ecs

        mock_boto3.client.side_effect = client_factory

        cf.describe_stacks.return_value = {
            "Stacks": [{"StackStatus": "CREATE_COMPLETE"}]
        }
        cf.list_stack_resources.return_value = {
            "StackResourceSummaries": [
                {
                    "LogicalResourceId": "ECSCluster",
                    "ResourceType": "AWS::ECS::Cluster",
                    "PhysicalResourceId": "arn:aws:ecs:us-east-1:123:cluster/nova",
                    "ResourceStatus": "CREATE_COMPLETE",
                },
                {
                    "LogicalResourceId": "TranscriptionService",
                    "ResourceType": "AWS::ECS::Service",
                    "PhysicalResourceId": "arn:aws:ecs:us-east-1:123:service/nova/transcription",
                    "ResourceStatus": "CREATE_COMPLETE",
                },
            ]
        }

        infra.cmd_stop_compute("dev")

        ecs.update_service.assert_called_once_with(
            cluster="arn:aws:ecs:us-east-1:123:cluster/nova",
            service="arn:aws:ecs:us-east-1:123:service/nova/transcription",
            desiredCount=0,
        )
        captured = capsys.readouterr()
        assert "desired count set to 0" in captured.out
