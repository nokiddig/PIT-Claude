"""Email to the assignee when a report is assigned to them or gets a new comment (DEC-35, review D-04).

The mail goes through an outside provider (Gmail in production) and stays in mailboxes, so it carries only
the report code and a link: never the title, severity or comment text. Opening the link still needs a
Vulntrack session and read access. Mail leaves only after the write commits, and a delivery failure never
undoes or blocks the change: it is logged without report content or addresses.
"""

import logging
import smtplib

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.urls import reverse

from apps.audit.email_backend import error_label
from apps.audit.models import EmailKind
from apps.core.permissions import AppAccess

from .models import VulnStatus

log = logging.getLogger(__name__)

ASSIGNED = EmailKind.ASSIGNED
COMMENTED = EmailKind.COMMENTED

_TEXT = {
    ASSIGNED: ("Vulntrack · {code}: bạn được giao xử lý",
               "Bạn được giao xử lý báo cáo {code} trên Vulntrack."),
    COMMENTED: ("Vulntrack · {code}: có bình luận mới",
                "Báo cáo {code} bạn đang xử lý có bình luận mới."),
}


def _may_receive(vuln, recipient, actor):
    # Developers never hear about drafts or anything they cannot open (DEC-03); nobody is told about
    # their own action.
    return (
        recipient is not None
        and recipient.pk != actor.pk
        and recipient.is_active
        and recipient.is_verified
        and vuln.status != VulnStatus.DRAFT
        and AppAccess(recipient, vuln.application).can_view_vuln(vuln)
    )


def _deliver(kind, vuln_id, code, recipient_id, address):
    subject, intro = (text.format(code=code) for text in _TEXT[kind])
    link = settings.SITE_URL + reverse("findings:detail", args=[vuln_id])
    body = f"{intro}\n\nMở báo cáo (cần đăng nhập):\n{link}\n\nEmail tự động từ Vulntrack, vui lòng không trả lời."
    message = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [address])
    message.log_kind = kind  # the email log keeps the body of these two kinds only (DEC-36)
    try:
        message.send(fail_silently=False)
    except (smtplib.SMTPException, OSError) as exc:  # OSError covers refused connections and timeouts
        log.warning("notification email not sent (kind=%s, vulnerability=%s, user=%s, error=%s)",
                    kind, vuln_id, recipient_id, error_label(exc))


def notify(kind, vuln, recipient, actor):
    """Queue one email to `recipient`. Call inside the write transaction; it is sent only if that commits."""
    if not _may_receive(vuln, recipient, actor):
        return
    args = (kind, vuln.pk, vuln.vuln_code, recipient.pk, recipient.email)
    transaction.on_commit(lambda: _deliver(*args))
