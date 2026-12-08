from collections import Counter

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.findings.models import Vulnerability, VulnStatusLog

from .factories import TempMediaMixin


@override_settings(DEBUG=True)
class SeedDemoTests(TempMediaMixin, TestCase):
    def test_two_accounts_per_role_and_consistent_history(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))
        self.assertEqual(Counter(User.objects.values_list("global_role", flat=True)),
                         {"admin": 2, "lead": 2, "pentester": 2, "developer": 2})
        for vuln in Vulnerability.objects.all():
            last = VulnStatusLog.objects.filter(vulnerability=vuln).order_by("changed_at").last()
            self.assertEqual(last.new_status, vuln.status, vuln.vuln_code)
            if vuln.assigned_to_id:
                self.assertTrue(vuln.application.members.filter(
                    user_id=vuln.assigned_to_id, app_role__in=["dev_maintainer", "dev_viewer"]).exists())

    def test_second_run_needs_force_and_replaces_data(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=open("/dev/null", "w"))
        count = Vulnerability.objects.count()
        call_command("seed_demo", "--force", stdout=open("/dev/null", "w"))
        self.assertEqual(Vulnerability.objects.count(), count)

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=open("/dev/null", "w"))
