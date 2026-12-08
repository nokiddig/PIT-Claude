from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver


@receiver(user_logged_in)
def remember_session_epoch(sender, request, user, **kwargs):
    request.session["epoch"] = user.session_epoch
