import pytest

from x_mcp.policy import PermissionDenied, require_operation


BASE_POLICY = {
    "permissions": {"read_users": True},
    "safety": {
        "deny_unlisted_operations": True,
        "writes_enabled": False,
    },
}


def test_allowed_read_requires_its_granted_scope():
    require_operation("read_users", "users.read", {"users.read"}, BASE_POLICY)


def test_unlisted_operation_is_denied():
    with pytest.raises(PermissionDenied):
        require_operation("delete_post", "tweet.write", {"tweet.write"}, BASE_POLICY)


def test_write_mode_cannot_be_enabled_in_read_only_release():
    policy = {
        **BASE_POLICY,
        "safety": {**BASE_POLICY["safety"], "writes_enabled": True},
    }
    with pytest.raises(PermissionDenied):
        require_operation("read_users", "users.read", {"users.read"}, policy)


def test_missing_scope_is_denied():
    with pytest.raises(PermissionDenied):
        require_operation("read_users", "users.read", set(), BASE_POLICY)
