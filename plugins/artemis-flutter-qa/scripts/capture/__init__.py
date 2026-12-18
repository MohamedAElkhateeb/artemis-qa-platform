"""Capture adapters: each one turns the app's HTTP log lines (logcat) into the same redacted evidence files.

pretty_dio  Flutter apps that print with PrettyDioLogger
rn_http     React Native apps that print with react-native/artemisHttpLogger.js
"""
ADAPTERS = ("pretty_dio", "rn_http")


def load(name):
    """The adapter module for a profile's capture.adapter, or None ("none" or unknown)."""
    if name == "pretty_dio":
        from capture import pretty_dio
        return pretty_dio
    if name == "rn_http":
        from capture import rn_http
        return rn_http
    return None
