import json
import logging

import pytest

from x_mcp import server
from x_mcp.audit import record_event
from x_mcp.policy import PermissionDenied


def test_audit_record_is_structured_and_excludes_sensitive_values(caplog):
    with caplog.at_level(logging.INFO, logger="storm_x_mcp.audit"):
        record_event("search_posts", "failed", "provider_error")

    event = json.loads(caplog.records[0].message)
    assert event["event"] == "x_mcp_operation"
    assert event["operation"] == "search_posts"
    assert event["outcome"] == "failed"
    assert "access-token-do-not-log" not in caplog.text
    assert "private search phrase" not in caplog.text


def test_audit_reason_is_allow_listed(caplog):
    with caplog.at_level(logging.INFO, logger="storm_x_mcp.audit"):
        record_event("read_users", "denied", "secret-bearing-exception")
    event = json.loads(caplog.records[0].message)
    assert "reason" not in event
    assert "secret-bearing-exception" not in caplog.text


@pytest.mark.asyncio
async def test_denied_read_is_audited_and_action_is_not_called(monkeypatch, caplog):
    async def forbidden_action():
        pytest.fail("denied operation must not call the provider")

    def deny(_operation, _scope):
        raise PermissionDenied("not allowed")

    monkeypatch.setattr(server, "_require", deny)
    with (
        caplog.at_level(logging.INFO, logger="storm_x_mcp.audit"),
        pytest.raises(PermissionDenied),
    ):
        await server._audited_read("delete_post", "tweet.write", forbidden_action)

    events = [json.loads(record.message) for record in caplog.records]
    assert [event["outcome"] for event in events] == ["started", "denied"]
    assert events[-1]["reason"] == "policy_denied"
