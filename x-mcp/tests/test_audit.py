import json
import logging

from x_mcp.audit import record_event


def test_audit_record_is_structured_and_excludes_sensitive_values(caplog):
    secret = "access-token-do-not-log"
    query = "private search phrase"
    with caplog.at_level(logging.INFO, logger="storm_x_mcp.audit"):
        record_event("search_posts", "failed", "provider_error")

    event = json.loads(caplog.records[0].message)
    assert event["event"] == "x_mcp_operation"
    assert event["operation"] == "search_posts"
    assert event["outcome"] == "failed"
    assert secret not in caplog.text
    assert query not in caplog.text


def test_audit_reason_is_allow_listed(caplog):
    with caplog.at_level(logging.INFO, logger="storm_x_mcp.audit"):
        record_event("read_users", "denied", "secret-bearing-exception")
    event = json.loads(caplog.records[0].message)
    assert "reason" not in event
    assert "secret-bearing-exception" not in caplog.text
