"""Decides whether a database address is safe to run tests against."""

from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_local_url(url: str) -> bool:
    """Return True only if the address certainly points to this machine."""
    try:
        parsed = make_url(url)
    except (ArgumentError, ValueError):
        return False
    # ?host= / ?hostaddr= / ?service= would override the host in the address.
    if {"host", "hostaddr", "service"} & set(parsed.query):
        return False
    return parsed.host in LOCAL_HOSTS
