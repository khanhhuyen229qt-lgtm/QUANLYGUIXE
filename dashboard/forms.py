import re
import secrets

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from parking.models import Customer, Vehicle,SubscriptionPlan,Subscription
from .roles import CUSTOMER_GROUP


class CustomerRegistrationForm(forms.Form):
    VEHICLE_TYPES = (
        ("motorbike", "Xe máy xăng"),
        ("electric_bike", "Xe máy điện"),
        ("car", "Ô tô xăng"),
        ("electric_car", "Ô tô điện"),
    )

    full_name = forms.CharField(max_length=100, label="Họ và tên")
    phone = forms.CharField(max_length=15, label="Số điện thoại")
    license_plate = forms.CharField(max_length=20, label="Biển số xe")
    vehicle_type = forms.ChoiceField(choices=VEHICLE_TYPES, label="Loại xe")
    password = forms.CharField(
        label="Mật khẩu", strip=False, widget=forms.PasswordInput
    )
    confirm_password = forms.CharField(
        label="Nhập lại mật khẩu", strip=False, widget=forms.PasswordInput
    )

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if not name:
            raise ValidationError("Vui lòng nhập họ tên.")
        return name

    def clean_phone(self):
        phone = re.sub(r"[\s().-]", "", self.cleaned_data["phone"])
        if not re.fullmatch(r"\+?\d{9,15}", phone):
            raise ValidationError("Số điện thoại cần có từ 9 đến 15 chữ số.")
        if Customer.objects.filter(phone=phone).exists():
            raise ValidationError("Số điện thoại này đã được đăng ký.")
        User = get_user_model()
        if User.objects.filter(username=phone).exists():
            raise ValidationError("Số điện thoại này đã có tài khoản.")
        return phone

    def clean_license_plate(self):
        plate = re.sub(r"\s+", "", self.cleaned_data["license_plate"]).upper()
        if not plate:
            raise ValidationError("Vui lòng nhập biển số xe.")
        if Vehicle.objects.filter(license_plate=plate).exists():
            raise ValidationError("Biển số này đã được đăng ký.")
        return plate

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirmation = cleaned.get("confirm_password")
        if password and confirmation and password != confirmation:
            self.add_error("confirm_password", "Mật khẩu nhập lại chưa khớp.")
        if password:
            candidate = get_user_model()(username=cleaned.get("phone", ""))
            try:
                validate_password(password, candidate)
            except ValidationError as error:
                self.add_error("password", error)
        return cleaned

    def save(self):
        if not self.is_valid():
            raise ValueError("Chỉ lưu được form hợp lệ.")

        data = self.cleaned_data
        User = get_user_model()
        user = None
        customer = None
        try:
            user = User.objects.create_user(
                username=data["phone"],
                password=data["password"],
                first_name=data["full_name"],
            )
            customer = Customer.objects.create(
                user=user,
                full_name=data["full_name"],
                phone=data["phone"],
            )
            Vehicle.objects.create(
                customer=customer,
                license_plate=data["license_plate"],
                vehicle_type=data["vehicle_type"],
                qr_code=secrets.token_urlsafe(24),
            )
            customer_group = Group.objects.get(name=CUSTOMER_GROUP)
            user.groups.add(customer_group)
        except (IntegrityError, Group.DoesNotExist) as error:
            if customer is not None and customer.pk:
                customer.delete()
            if user is not None and user.pk:
                user.delete()
            if isinstance(error, Group.DoesNotExist):
                raise ValidationError(
                    "Chưa khởi tạo nhóm khách hàng. Hãy chạy lệnh migrate rồi thử lại."
                )
            raise ValidationError(
                "Số điện thoại hoặc biển số xe đã được tài khoản khác đăng ký."
            )
        return user

class SubscriptionForm(forms.Form):
    license_plate = forms.CharField(max_length=20, label="Biển số xe")
    plan = forms.ModelChoiceField(
        queryset=SubscriptionPlan.objects.filter(is_active=True), label="Gói thẻ"
    )

    def clean(self):
        data = super().clean()
        plate, plan = data.get("license_plate"), data.get("plan")
        if not plate or not plan:
            return data
        vehicle = Vehicle.objects.filter(license_plate__iexact=plate.strip()).first()
        if vehicle is None:
            raise forms.ValidationError("Biển số này chưa được đăng ký trong hệ thống.")
        if plan.vehicle_type != vehicle.vehicle_type:
            raise forms.ValidationError("Gói này không áp dụng cho loại xe này.")
        data["vehicle"] = vehicle
        return data