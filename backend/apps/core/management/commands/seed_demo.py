"""Load demo data for local development (`make seed`).

Only rows that belong to the demo (demo usernames and application codes from `_demo_data`) are
removed on a re-run with --force. If anything outside the demo references a demo account, the
command stops instead of deleting it.
"""

import datetime as dt
import hashlib
import struct
import zlib

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from apps.accounts.models import User
from apps.applications.models import Application, ApplicationMember
from apps.attachments.models import Attachment
from apps.audit.models import AuditEvent
from apps.engagements.models import Engagement
from apps.findings.models import SLA_DAYS, Tag, VulnComment, Vulnerability, VulnStatus, VulnStatusLog
from apps.findings.services import due_date_from

from . import _demo_data as data

THEMES = {"pentest.khanh": "dark", "dev.thao": "blueprint"}  # show that the choice is per user
SEVERITY_RGB = {
    "critical": (143, 29, 82), "high": (217, 72, 15), "medium": (210, 169, 42),
    "low": (47, 109, 181), "info": (74, 155, 110),
}


def png_bytes(accent, variant=0, width=480, height=270):
    """A small screenshot-like PNG so evidence previews have something to show."""
    background, title_bar, text = (244, 245, 247), (31, 41, 51), (203, 210, 217)
    widths = [380, 300, 410, 250, 340, 280, 360]
    highlight = variant % len(widths)
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type None
        line = (y - 52) // 26 if y >= 52 else -1
        in_line = 0 <= line < len(widths) and (y - 52) % 26 < 10
        for x in range(width):
            if y < 28:
                color = title_bar if x > 60 or y < 10 or y > 18 or x % 18 > 10 else accent
            elif x < 6:
                color = accent
            elif in_line and 30 <= x < 30 + widths[line]:
                color = accent if line == highlight else text
            else:
                color = background
            raw.extend(color)

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


class Command(BaseCommand):
    help = "Nạp dữ liệu demo: 2 tài khoản mỗi vai trò, application, engagement, Vulnerability, bình luận, minh chứng."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true",
                            help="Xóa dữ liệu demo cũ (theo tên đăng nhập và mã application demo) rồi nạp lại.")
        parser.add_argument("--allow-production", action="store_true",
                            help="Cho phép chạy khi DJANGO_DEBUG tắt. Chỉ dùng cho môi trường thử nghiệm.")

    # ------------------------------------------------------------------ entry point
    def handle(self, *args, force=False, allow_production=False, **options):
        if not settings.DEBUG and not allow_production:
            raise CommandError("DJANGO_DEBUG đang tắt. Dữ liệu demo chỉ dành cho môi trường phát triển "
                               "(thêm --allow-production nếu thật sự cần).")
        usernames = [u[0] for u in data.USERS]
        codes = [a[0] for a in data.APPLICATIONS]
        exists = (User.objects.filter(username__in=usernames).exists()
                  or Application.objects.filter(app_code__in=codes).exists())
        if exists and not force:
            raise CommandError("Đã có dữ liệu demo. Chạy lại với --force để xóa và nạp lại.")

        self.now = timezone.now()
        self.today = timezone.localdate()
        self.stored = []  # files written during this run, removed again if the transaction fails
        old_files = []
        try:
            with transaction.atomic():
                if exists:
                    old_files = self._purge(usernames, codes)
                self._seed()
        except Exception:
            for name in self.stored:
                Attachment.file.field.storage.delete(name)
            raise
        for name in old_files:  # only after the commit, so a failed run keeps the old evidence
            Attachment.file.field.storage.delete(name)
        self._report()

    # ------------------------------------------------------------------ cleanup
    def _purge(self, usernames, codes):
        vulns = Vulnerability.objects.filter(application__app_code__in=codes)
        attachments = Attachment.objects.filter(vulnerability__in=vulns)
        files = [name for name in attachments.values_list("file", flat=True) if name]
        attachments.delete()
        vulns.delete()  # comments, status logs and tag links cascade
        Engagement.objects.filter(application__app_code__in=codes).delete()
        Application.objects.filter(app_code__in=codes).delete()  # memberships cascade
        Tag.objects.filter(name__in=[t[0] for t in data.TAGS], vulnerabilities__isnull=True).delete()
        demo_users = User.objects.filter(username__in=usernames)
        AuditEvent.objects.filter(actor__in=demo_users).delete()
        try:
            demo_users.delete()
        except ProtectedError as exc:
            raise CommandError(
                "Tài khoản demo đang được dữ liệu ngoài demo tham chiếu (báo cáo, bình luận, membership...). "
                "Không xóa tự động; xử lý thủ công trước khi chạy lại."
            ) from exc
        return files

    # ------------------------------------------------------------------ helpers
    def _ago(self, days, hour=9, minute=0):
        """A moment `days` ago at office hours, never in the future."""
        moment = self.now - dt.timedelta(days=days)
        local = timezone.localtime(moment).replace(hour=hour, minute=minute, second=0, microsecond=0)
        return min(local, self.now - dt.timedelta(minutes=5))

    def _audit(self, actor, action, obj, when, label="", details=None, object_type=None):
        event = AuditEvent.objects.create(
            actor=actor, action=action,
            object_type=object_type or obj._meta.model_name, object_id=obj.pk,
            object_label=(label or str(obj))[:255], details=details or {}, ip_address="10.20.0.15",
        )
        AuditEvent.objects.filter(pk=event.pk).update(created_at=when)

    # ------------------------------------------------------------------ seed
    def _seed(self):
        self.users = self._users()
        self.apps = self._applications()
        self._memberships()
        self.engagements = self._engagements()
        # Tag names are unique regardless of case; reuse a tag someone already created.
        self.tags = {
            name: Tag.objects.filter(name__iexact=name).first() or Tag.objects.create(name=name, color_hex=color)
            for name, color in data.TAGS
        }
        self.vuln_count = 0
        # Codes follow creation time inside each application, so create the oldest first.
        for spec in sorted(data.VULNERABILITIES, key=lambda s: -s["age"]):
            self._vulnerability(spec)
        self._exports()

    def _users(self):
        users = {}
        joined = self._ago(430)
        admin = None
        for i, (username, full_name, email, role) in enumerate(data.USERS):
            user = User.objects.create_user(
                username=username, email=email, full_name=full_name, password=data.DEMO_PASSWORD,
                global_role=role, email_verified_at=joined, created_at=joined,
                ui_theme=THEMES.get(username, "system"),
            )
            user.last_login = self._ago(i % 3, hour=8 + i)
            user.save(update_fields=["last_login"])
            users[username] = user
            if admin is None:
                admin = user
            else:
                self._audit(admin, "user.create", user, joined, label=user.username,
                            details={"role": role, "email": email})
        return users

    def _applications(self):
        admin = self.users["admin.linh"]
        apps = {}
        for code, name, team, criticality, description, status in data.APPLICATIONS:
            created = self._ago(425)
            app = Application.objects.create(app_code=code, name=name, owner_team=team, criticality=criticality,
                                             description=description, status="active", created_at=created)
            self._audit(admin, "application.create", app, created, label=code)
            if status == "archived":
                app.status = status
                app.save(update_fields=["status", "updated_at"])
                self._audit(self.users["admin.quang"], "application.archive", app, self._ago(180), label=code)
            apps[code] = app
        return apps

    def _memberships(self):
        admin = self.users["admin.linh"]
        for i, (code, username, role) in enumerate(data.MEMBERSHIPS):
            when = self._ago(420 - i, hour=10)
            app = self.apps[code]
            ApplicationMember.objects.create(application=app, user=self.users[username], app_role=role,
                                             assigned_by=admin, assigned_at=when)
            self._audit(admin, "membership.grant", app, when, label=code, details={"user": username, "role": role})

    def _engagements(self):
        engagements = {}
        for key, code, name, start, end, status, creator, scope, final in data.ENGAGEMENTS:
            created = self._ago(max(-start, 0) + 5, hour=14)
            engagement = Engagement.objects.create(
                application=self.apps[code], name=name, scope=scope, final_comment=final,
                start_date=self.today + dt.timedelta(days=start),
                end_date=self.today + dt.timedelta(days=end) if end is not None else None,
                status=status, created_by=self.users[creator], created_at=created,
            )
            self._audit(self.users[creator], "engagement.create", engagement, created, label=name)
            if status == "archived":
                self._audit(self.users["admin.quang"], "engagement.archive", engagement, self._ago(-start - 30),
                            label=name)
            engagements[key] = engagement
        return engagements

    # ------------------------------------------------------------------ vulnerabilities
    def _path(self, spec):
        """Status steps (status, actor username, note) leading to the spec's final state."""
        status, reporter = spec["status"], spec["reporter"]
        assignee = spec.get("assignee")
        final = spec.get("final", "")
        steps = [(VulnStatus.DRAFT, reporter, "")]
        if status == VulnStatus.DRAFT:
            return steps
        steps.append((VulnStatus.NEW, reporter, ""))
        if status == VulnStatus.NEW:
            return steps
        if status == VulnStatus.WONT_FIX:
            steps.append((VulnStatus.WONT_FIX, data.APP_LEADS[spec["app"]], final))
            return steps
        steps.append((VulnStatus.IN_PROGRESS, assignee, ""))
        if spec.get("retest_failed"):
            steps.append((VulnStatus.IN_REVIEW, assignee, ""))
            steps.append((VulnStatus.IN_PROGRESS, reporter, spec["retest_note"]))
        if status == VulnStatus.IN_PROGRESS:
            return steps
        steps.append((VulnStatus.IN_REVIEW, assignee, ""))
        if status == VulnStatus.IN_REVIEW:
            return steps
        steps.append((VulnStatus.FIXED, reporter, final))
        return steps

    def _times(self, spec, created, count):
        """Draft at `created`, publication within a day, the remaining steps spread up to `last`."""
        if count == 1:
            return [created]
        last = self._ago(spec["last"], hour=16)
        if last <= created:
            raise CommandError(f"Dữ liệu demo sai: '{spec['title']}' có last >= age.")
        published = min(created + dt.timedelta(hours=6), created + (last - created) / 2) if count > 2 else last
        times = [created, published]
        rest = count - 2
        for i in range(1, rest + 1):
            times.append(published + (last - published) * i / rest)
        # Move intermediate steps into office hours when that keeps the order intact.
        for i in range(2, count - 1):
            moved = timezone.localtime(times[i]).replace(hour=9 + (i * 3) % 8, minute=(i * 13) % 60)
            if times[i - 1] < moved < times[i + 1]:
                times[i] = moved
        return times

    def _vulnerability(self, spec):
        app = self.apps[spec["app"]]
        reporter = self.users[spec["reporter"]]
        assignee = self.users[spec["assignee"]] if spec.get("assignee") else None
        created = self._ago(spec["age"], hour=9, minute=30)
        steps = self._path(spec)
        times = self._times(spec, created, len(steps))
        status = steps[-1][0]
        published = len(steps) > 1

        app.vuln_seq += 1
        app.save(update_fields=["vuln_seq", "updated_at"])
        vuln = Vulnerability.objects.create(
            vuln_code=f"{app.app_code}-{app.vuln_seq:03d}", application=app,
            engagement=self.engagements[spec["eng"]], title=spec["title"], status=status,
            severity=spec["severity"], cvss_score=spec.get("cvss"), cvss_vector=spec.get("vector", ""),
            affected_assets=spec.get("assets", []), description=spec["description"],
            technical_details=spec.get("technical", ""), poc=spec.get("poc", ""), impact=spec.get("impact", ""),
            recommendation=spec.get("recommendation", ""), created_by=reporter, created_at=created,
            updated_at=times[-1],
        )
        vuln.tags.set([self.tags[name] for name in spec.get("tags", [])])

        previous = None
        for (new_status, actor, note), when in zip(steps, times, strict=True):
            VulnStatusLog.objects.create(vulnerability=vuln, changed_by=self.users[actor], old_status=previous,
                                         new_status=new_status, note=note, changed_at=when)
            previous = new_status

        updates = {"revision": len(steps)}
        if assignee and published:
            updates["assigned_to"] = assignee
            if "due_in" in spec:
                due_day = self.today + dt.timedelta(days=spec["due_in"])
            else:
                due_day = timezone.localtime(times[1]).date() + dt.timedelta(days=SLA_DAYS[spec["severity"]])
            updates["due_date"] = due_date_from(due_day)
            updates["revision"] += 1
            self._audit(reporter, "vulnerability.assign", vuln, times[1], label=vuln.vuln_code,
                        details={"from": None, "to": assignee.username, "due": due_day.isoformat()})
        if status in (VulnStatus.FIXED, VulnStatus.WONT_FIX):
            updates["final_comment"] = spec.get("final", "")
            updates["closed_at"] = times[-1]
            if status == VulnStatus.FIXED:
                updates["fixed_at"] = times[-1]

        for section, kind, name in spec.get("files", []):
            if section == "retest_evidence":
                when = times[-1] - dt.timedelta(hours=1)
            else:
                when = created + dt.timedelta(hours=1)
            attachment = self._attach(vuln, reporter, section, kind, name, when)
            if kind == "inline":
                updates["poc"] = vuln.poc.replace("(INLINE)", f"({attachment.content_url})")

        for username, days_ago, text, internal in spec.get("comments", []):
            when = self._ago(days_ago, hour=11, minute=15)
            if when <= created:
                raise CommandError(f"Dữ liệu demo sai: bình luận trước khi tạo báo cáo '{spec['title']}'.")
            VulnComment.objects.create(vulnerability=vuln, user=self.users[username], content=text,
                                       is_internal=internal, created_at=when, updated_at=when)

        Vulnerability.objects.filter(pk=vuln.pk).update(**updates)
        self.vuln_count += 1

    def _attach(self, vuln, user, section, kind, name, when):
        if kind in ("png", "inline"):
            content, mime = png_bytes(SEVERITY_RGB[vuln.severity], variant=self.vuln_count), "image/png"
        else:
            content, mime = data.TEXT_FILES[kind.split(":", 1)[1]].encode(), "text/plain"
        attachment = Attachment(
            vulnerability=vuln, uploaded_by=user, file_name=name, mime_type=mime, size=len(content),
            sha256=hashlib.sha256(content).hexdigest(), is_inline=kind == "inline",
            section="general" if kind == "inline" else section, created_at=when,
        )
        attachment.file.save("upload", ContentFile(content), save=False)
        self.stored.append(attachment.file.name)
        attachment.save()
        self._audit(user, "attachment.upload", vuln, when, label=vuln.vuln_code,
                    details={"file": name, "sha256": attachment.sha256, "inline": kind == "inline"})
        return attachment

    def _exports(self):
        for key, username in (("pay-q3", "lead.hoa"), ("crm-2026", "lead.tuan"), ("mob-18", "pentest.mai")):
            engagement = self.engagements[key]
            when = self._ago((self.today - engagement.end_date).days - 1, hour=17)
            self._audit(self.users[username], "engagement.export", engagement, when, label=engagement.name)

    # ------------------------------------------------------------------ output
    def _report(self):
        self.stdout.write(self.style.SUCCESS(
            f"Đã nạp {len(data.USERS)} tài khoản, {len(data.APPLICATIONS)} application, "
            f"{len(data.ENGAGEMENTS)} engagement, {self.vuln_count} Vulnerability."
        ))
        self.stdout.write(f"Mật khẩu chung: {data.DEMO_PASSWORD}")
        for username, full_name, _email, role in data.USERS:
            self.stdout.write(f"  {role:<10} {username:<15} {full_name}")
