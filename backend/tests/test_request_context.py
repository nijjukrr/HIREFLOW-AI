from backend.app.main import safe_request_id


def test_request_id_accepts_safe_values_and_replaces_untrusted_values():
    assert safe_request_id("trace-123:child_4") == "trace-123:child_4"
    assert safe_request_id("x" * 101) != "x" * 101
    assert "\n" not in safe_request_id("forged\nlog-entry")
    assert len(safe_request_id(None)) == 36
