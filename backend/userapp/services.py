import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from firebase_admin import auth, exceptions as firebase_exceptions

logger = logging.getLogger(__name__)


class UserService:

    @staticmethod
    def delete_user(user):
        """
        Delete a user atomically. The DB row is removed inside a transaction;
        the Firebase account is deleted in an on_commit hook so the two operations
        only diverge if Firebase is unreachable after a successful DB commit
        (in which case the orphaned Firebase account is logged for manual cleanup).
        """
        firebase_uid = user.firebase_uid

        with transaction.atomic():
            user._do_delete()
            if firebase_uid:
                transaction.on_commit(
                    lambda uid=firebase_uid: UserService._delete_firebase_user(uid)
                )

    @staticmethod
    def perform_ban(user, duration: timedelta):
        """
        Ban a user for the given duration. DB fields are updated inside a transaction;
        the Firebase account is disabled in an on_commit hook.
        Pass timedelta.max (or a very large timedelta) for a permanent ban.
        """
        with transaction.atomic():
            user.is_banned = True
            user.ban_started_at = timezone.now()
            user.ban_duration = duration
            user.save(update_fields=["is_banned", "ban_started_at", "ban_duration"])

            if user.firebase_uid:
                transaction.on_commit(
                    lambda uid=user.firebase_uid: UserService._disable_firebase_user(uid)
                )

    @staticmethod
    def perform_unban(user):
        """
        Remove a ban. DB fields are cleared inside a transaction; the Firebase account
        is re-enabled in an on_commit hook.
        """
        with transaction.atomic():
            user.is_banned = False
            user.ban_duration = timedelta(days=0)
            user.save(update_fields=["is_banned", "ban_duration"])

            if user.firebase_uid:
                transaction.on_commit(
                    lambda uid=user.firebase_uid: UserService._enable_firebase_user(uid)
                )

    # ------------------------------------------------------------------ #
    # Private Firebase helpers — never raise; failures are logged instead #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _delete_firebase_user(uid: str):
        try:
            auth.delete_user(uid)
        except firebase_exceptions.NotFoundError:
            pass  # already deleted from Firebase — that's fine
        except firebase_exceptions.FirebaseError:
            logger.exception(
                "Firebase deletion failed for uid=%s — account may need manual cleanup",
                uid,
            )

    @staticmethod
    def _disable_firebase_user(uid: str):
        try:
            auth.update_user(uid, disabled=True)
        except firebase_exceptions.FirebaseError:
            logger.exception(
                "Firebase disable failed for uid=%s — account may still be active",
                uid,
            )

    @staticmethod
    def _enable_firebase_user(uid: str):
        try:
            auth.update_user(uid, disabled=False)
        except firebase_exceptions.FirebaseError:
            logger.exception(
                "Firebase enable failed for uid=%s — account may still be disabled",
                uid,
            )
