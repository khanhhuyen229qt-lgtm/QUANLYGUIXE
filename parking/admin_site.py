from django.contrib.admin import AdminSite, ModelAdmin
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AdminPasswordChangeForm,
    UserChangeForm,
    UserCreationForm,
)
from django.contrib.auth.models import Group
from django.contrib import admin
from django.db.models import Count, Q

from dashboard.roles import ADMIN_GROUP, user_role
from .models import Customer, ParkingTicket, Vehicle,ParkingSlot,ParkingZone,SubscriptionPlan,Subscription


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

class ParkingZoneAdmin(AdminOnlyModelAdmin):
    list_display = ("zone_name", "vehicle_type","is_subscription_zone" ,"is_active", "total", "occupied", "available")
    list_filter = ("vehicle_type","is_subscription_zone" ,"is_active")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _total=Count("slots"),
            _occupied=Count("slots", filter=Q(slots__status="occupied")),
            _available=Count("slots", filter=Q(slots__status="available")),
        )

    @admin.display(description="Tổng chỗ")
    def total(self, obj):
        return obj._total

    @admin.display(description="Có xe")
    def occupied(self, obj):
        return obj._occupied

    @admin.display(description="Còn trống")
    def available(self, obj):
        return obj._available


class ParkingSlotAdmin(AdminOnlyModelAdmin):
    list_display = ("code", "zone", "status","row","col")
    list_editable = ("row", "col")
    list_filter = ("zone", "status")
    search_fields = ("code",)

class SubscriptionPlanAdmin(AdminOnlyModelAdmin):
    list_display = ("name", "plan_type", "vehicle_type", "duration_days", "price", "is_active")
    list_filter = ("plan_type", "vehicle_type", "is_active")


class SubscriptionAdmin(AdminOnlyModelAdmin):
    list_display = ("vehicle", "plan", "start_date", "end_date", "price_paid", "status")
    list_filter = ("status", "plan__plan_type")
    search_fields = ("vehicle__license_plate",)
    autocomplete_fields = ()

site = ParkingAdminSite(name="admin")
site.register(Customer, AdminOnlyModelAdmin)
site.register(Vehicle, AdminOnlyModelAdmin)
site.register(ParkingTicket, AdminOnlyModelAdmin)
site.register(get_user_model(), AdminOnlyUserAdmin)
site.register(Group, AdminOnlyGroupAdmin)
site.register(ParkingZone, ParkingZoneAdmin)
site.register(ParkingSlot, ParkingSlotAdmin)
site.register(SubscriptionPlan, SubscriptionPlanAdmin)
site.register(Subscription, SubscriptionAdmin)