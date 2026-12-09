"""Role helpers shared by dashboard views and the Django admin site."""

ADMIN_GROUP = "Admin"
STAFF_GROUP = "NhanVien"
CUSTOMER_GROUP = "KhachHang"


def user_role(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists():
        return ADMIN_GROUP
    if user.groups.filter(name=STAFF_GROUP).exists():
        return STAFF_GROUP
    if user.groups.filter(name=CUSTOMER_GROUP).exists():
        return CUSTOMER_GROUP
    return None
