from django.test import RequestFactory

from apps.core.services import get_client_ip


def _ip(**meta):
    return get_client_ip(RequestFactory().get("/", **meta))


def test_the_last_forwarded_value_wins_over_a_forged_first_one():
    assert _ip(HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9") == "203.0.113.9"


def test_without_the_header_the_remote_address_is_used():
    assert _ip(REMOTE_ADDR="198.51.100.4") == "198.51.100.4"


def test_garbage_gives_none():
    assert _ip(HTTP_X_FORWARDED_FOR="not-an-ip") is None
