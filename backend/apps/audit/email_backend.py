"""Email backend that keeps one email_logs row per outgoing message (DEC-36).

Every path that sends mail (account emails, Django's password reset, notifications) goes through
settings.EMAIL_BACKEND, so wrapping it logs them all. Delivery is handed to settings.EMAIL_INNER_BACKEND.
A body is stored only when the sender tagged the message with a kind in BODY_KEPT_KINDS; anything
untagged is logged as an account email without its body, so a new mail path cannot leak a live link.
"""

import logging

from django.conf import settings
from django.core.mail import get_connection
from django.core.mail.backends.base import BaseEmailBackend
from django.db import DatabaseError, transaction

from .models import BODY_KEPT_KINDS, EmailKind, EmailLog, EmailStatus

log = logging.getLogger(__name__)


def error_label(exc):
    # Name and SMTP code only: some SMTP errors embed the recipient address in their message.
    return f"{type(exc).__name__} {getattr(exc, 'smtp_code', '')}".strip()[:200]


class LoggingEmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        self.inner = get_connection(settings.EMAIL_INNER_BACKEND, fail_silently=fail_silently, **kwargs)

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:  # one at a time, so each row gets its own outcome
            try:
                delivered = self.inner.send_messages([message])
            except Exception as exc:  # recorded, then raised again: callers keep their own handling
                self._record(message, EmailStatus.FAILED, error_label(exc))
                raise
            if delivered:
                sent += delivered
                self._record(message, EmailStatus.SENT)
            else:  # the inner backend swallowed an error (fail_silently=True)
                self._record(message, EmailStatus.FAILED, "Không gửi được")
        return sent

    def _record(self, message, status, error=""):
        kind = getattr(message, "log_kind", EmailKind.ACCOUNT)
        if kind not in EmailKind.values:
            kind = EmailKind.ACCOUNT
        row = EmailLog(
            kind=kind,
            to_address=", ".join(message.recipients())[:500],
            subject=str(message.subject)[:255],
            body=message.body if kind in BODY_KEPT_KINDS else "",
            status=status,
            error=error,
        )
        try:
            with transaction.atomic():  # savepoint: a failed insert must not break the caller's transaction
                row.save()
        except DatabaseError:
            log.warning("email log row not written (kind=%s, status=%s)", kind, status)
