from datetime import timedelta

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin

from .forms import CustomUserCreationForm, CustomUserChangeForm
from .models import CustomUser, Profile
from .services import UserService


# ------------------------------------------------------------------ #
# Ban / unban actions                                                 #
# ------------------------------------------------------------------ #

def _make_ban_action(duration: timedelta, label: str):
    def action(modeladmin, request, queryset):
        for user in queryset:
            UserService.perform_ban(user, duration)
        modeladmin.message_user(
            request,
            f"{queryset.count()} user(s) banned ({label}).",
            messages.SUCCESS,
        )

    action.__name__ = f"ban_{label.replace(' ', '_')}"
    action.short_description = f"Ban selected users — {label}"
    return action


ban_1_day = _make_ban_action(timedelta(days=1), "1 day")
ban_7_days = _make_ban_action(timedelta(days=7), "7 days")
ban_30_days = _make_ban_action(timedelta(days=30), "30 days")
ban_permanent = _make_ban_action(timedelta(days=36500), "permanent")  # ~100 years


def unban_users(modeladmin, request, queryset):
    for user in queryset:
        UserService.perform_unban(user)
    modeladmin.message_user(
        request,
        f"{queryset.count()} user(s) unbanned.",
        messages.SUCCESS,
    )


unban_users.short_description = "Unban selected users"


# ------------------------------------------------------------------ #
# Admin classes                                                       #
# ------------------------------------------------------------------ #

class CustomUserAdmin(UserAdmin):
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    model = CustomUser
    list_display = ["email", "username", "is_staff", "is_active", "is_banned", "ban_expires_at"]
    list_filter = ["is_banned", "is_staff", "is_active"]
    actions = [ban_1_day, ban_7_days, ban_30_days, ban_permanent, unban_users]

    fieldsets = UserAdmin.fieldsets + (
        ("Ban info", {"fields": ("is_banned", "ban_duration", "ban_started_at")}),
        ("Firebase", {"fields": ("firebase_uid",)}),
    )

    def delete_queryset(self, request, queryset):
        """Bulk delete via the service so each Firebase account is also removed."""
        for user in queryset:
            UserService.delete_user(user)

    def delete_model(self, request, obj):
        """Single-object delete via the service (also calls model.delete() internally)."""
        UserService.delete_user(obj)


admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(Profile)
