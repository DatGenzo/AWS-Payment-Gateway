"""D2: dùng dữ liệu giả cho CloudFormation, không cần tài khoản AWS."""
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, NoCredentialsError

from scripts import api_test as api


CI = "https://example.execute-api.us-east-1.amazonaws.com/ci"
DEV = CI.replace("/ci", "/dev")
STACK = "payment-gateway-ci"


def test_extract_api_url():
    outputs = [
        {"OutputKey": "Other", "OutputValue": DEV},
        {"OutputKey": "ApiUrl", "OutputValue": f" {CI}/ "},
    ]
    assert api.api_url_from_outputs(outputs) == CI


@pytest.mark.parametrize("outputs", [None, [], [{"OutputKey": "Other"}],
                                     [{"OutputKey": "ApiUrl", "OutputValue": " "}]])
def test_missing_output(outputs):
    with pytest.raises(ValueError, match="ApiUrl"):
        api.api_url_from_outputs(outputs)


@pytest.fixture
def cloudformation(monkeypatch):
    client = Mock()
    def fake_client(service, region_name):
        assert (service, region_name) == ("cloudformation", "us-east-1")
        return client
    monkeypatch.setattr("boto3.client", fake_client)
    monkeypatch.setenv("API_URL", DEV)
    return client


def test_stack_takes_priority(cloudformation):
    outputs = [{"OutputKey": "ApiUrl", "OutputValue": CI}]
    cloudformation.describe_stacks.return_value = {"Stacks": [{"Outputs": outputs}]}
    assert api.resolve_api_url(STACK) == CI
    cloudformation.describe_stacks.assert_called_once_with(StackName=STACK)


@pytest.mark.parametrize("url", [DEV, CI])
def test_environment_only(monkeypatch, cloudformation, url):
    monkeypatch.setenv("API_URL", url + "/")
    assert api.resolve_api_url() == url
    cloudformation.describe_stacks.assert_not_called()


@pytest.mark.parametrize("url", ["", "https://example.org/ci", DEV + "?a=1"])
def test_no_usable_url(monkeypatch, url):
    monkeypatch.setenv("API_URL", url)
    with pytest.raises(ValueError):
        api.resolve_api_url()


@pytest.mark.parametrize("stacks", [[], [{}], [{"Outputs": [{"OutputKey": "ApiUrl", "OutputValue": DEV}]}]])
def test_never_fall_back_to_dev(cloudformation, stacks):
    cloudformation.describe_stacks.return_value = {"Stacks": stacks}
    with pytest.raises(ValueError):
        api.resolve_api_url(STACK)


@pytest.mark.parametrize("error, message", [
    (ClientError({"Error": {"Code": "ValidationError"}}, "DescribeStacks"), "tìm thấy stack"),
    (ClientError({"Error": {"Code": "AccessDenied"}}, "DescribeStacks"), "AccessDenied"),
    (NoCredentialsError(), "phiên Lab"),
])
def test_cli_message(monkeypatch, cloudformation, capsys, error, message):
    monkeypatch.setattr("sys.argv", ["api_test.py", "--stack", STACK])
    cloudformation.describe_stacks.side_effect = error
    with pytest.raises(SystemExit) as exc:
        api.main()
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert message in err and "Traceback" not in err


def test_dry_run_skips_aws(monkeypatch, cloudformation, tmp_path, capsys):
    monkeypatch.setattr("sys.argv", ["api_test.py", "--stack", STACK, "--dry-run"])
    monkeypatch.setattr(api, "REPORT", tmp_path / "report.md")
    monkeypatch.setattr(api.requests, "request", Mock(side_effect=AssertionError))
    assert api.main() == 0
    assert "DRY RUN: 20" in capsys.readouterr().out
    cloudformation.describe_stacks.assert_not_called()
    assert not api.REPORT.exists()


def test_week3_keeps_both_runs(monkeypatch, tmp_path):
    assert api.REPORT.name == "results-week3.md"
    monkeypatch.setattr(api, "REPORT", tmp_path / api.REPORT.name)
    monkeypatch.setattr(api, "balances", lambda url: api.SEED)
    for source in ("--stack", "API_URL"):
        api.finish(CI, api.SEED, api.SEED, ["mock"], [], 1, source)
    report = api.REPORT.read_text(encoding="utf-8")
    assert report.count("## Stage `ci`") == 2
    assert "--stack" in report and "API_URL" in report and "tuần 2" not in report
