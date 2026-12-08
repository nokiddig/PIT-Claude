from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.core.http import client_ip


class ClientIpTests(SimpleTestCase):
    def request(self, forwarded=None):
        extra = {"REMOTE_ADDR": "10.0.0.2"}
        if forwarded:
            extra["HTTP_X_FORWARDED_FOR"] = forwarded
        return RequestFactory().get("/", **extra)

    @override_settings(BEHIND_TLS_PROXY=False)
    def test_direct_connection_ignores_forwarded_header(self):
        self.assertEqual(client_ip(self.request("6.6.6.6")), "10.0.0.2")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_behind_proxy_uses_the_address_the_proxy_added(self):
        # A client can pre-fill X-Forwarded-For; only the rightmost entry comes from our proxy.
        self.assertEqual(client_ip(self.request("6.6.6.6, 203.0.113.7")), "203.0.113.7")
        self.assertEqual(client_ip(self.request()), "10.0.0.2")
