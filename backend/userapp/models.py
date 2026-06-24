from django.db import models
from django.contrib.auth.models import AbstractUser
from cloudinary.models import CloudinaryField
from datetime import date, timedelta


class CustomUser(AbstractUser):
    firebase_uid = models.CharField(max_length=128, unique=True, null=True, blank=True)
    email = models.EmailField(unique=True)
    is_banned = models.BooleanField(default=False)  # type: ignore
    ban_duration = models.DurationField(default=timedelta(days=0))  # type: ignore
    ban_started_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.username

    @property
    def ban_expires_at(self):
        if not self.ban_started_at:
            return None
        return self.ban_started_at + self.ban_duration

    # ------------------------------------------------------------------ #
    # Service-backed actions — keeps business logic out of views / admin  #
    # ------------------------------------------------------------------ #

    def ban(self, duration: timedelta):
        from .services import UserService
        UserService.perform_ban(self, duration)

    def unban(self):
        from .services import UserService
        UserService.perform_unban(self)

    def delete(self, *args, **kwargs):
        from .services import UserService
        UserService.delete_user(self)

    def _do_delete(self, *args, **kwargs):
        """Raw ORM delete used internally by UserService inside a transaction."""
        super().delete(*args, **kwargs)


class Profile(models.Model):
    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name="profile"
    )
    DoB = models.DateField(blank=True, null=True)
    school = models.TextField(blank=True)
    workplace = models.TextField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    campus = models.CharField(max_length=255, blank=True)
    profile_pic = CloudinaryField("image", null=True, blank=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    @property
    def age(self):
        today = date.today()
        return (
            today.year
            - self.DoB.year
            - ((today.month, today.day) < (self.DoB.month, self.DoB.day))
        )

