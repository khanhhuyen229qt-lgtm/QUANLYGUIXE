from django.contrib.admin import AdminSite, ModelAdmin
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AdminPasswordChangeForm,
    UserChangeForm,
    UserCreationForm,
)
from django.contrib.auth.models import Group

from dashboard.roles import ADMIN_GROUP, user_role
from .models import Customer, ParkingTicket, Vehicle


class ParkingAdminSite(AdminSite):
    site_header = "Quản trị hệ thống bãi xe"
    site_title = "Quản trị Parkly"
    index_title = "Quản lý bãi xe"

    def has_permission(self, request):
        return request.user.is_active and user_role(request.user) == ADMIN_GROUP


class AdminOnlyModelAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_view_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_add_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_change_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_delete_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP


class AdminOnlyUserAdmin(ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    list_display = ("username", "email", "first_name", "last_name", "is_active")
    list_filter = ("is_active", "is_staff", "is_superuser", "groups")
    search_fields = ("username", "first_name", "last_name", "email")
    ordering = ("username",)
    filter_horizontal = ("groups", "user_permissions")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Thông tin cá nhân", {"fields": ("first_name", "last_name", "email")}),
        (
            "Quyền truy cập",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Ngày quan trọng", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "password1", "password2")}),
        (
            "Quyền truy cập",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups")},
        ),
    )

    def has_module_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_view_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_add_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_change_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_delete_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP


class AdminOnlyGroupAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_view_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_add_permission(self, request):
        return user_role(request.user) == ADMIN_GROUP

    def has_change_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP

    def has_delete_permission(self, request, obj=None):
        return user_role(request.user) == ADMIN_GROUP


site = ParkingAdminSite(name="admin")
site.register(Customer, AdminOnlyModelAdmin)
site.register(Vehicle, AdminOnlyModelAdmin)
site.register(ParkingTicket, AdminOnlyModelAdmin)
site.register(get_user_model(), AdminOnlyUserAdmin)
site.register(Group, AdminOnlyGroupAdmin)
