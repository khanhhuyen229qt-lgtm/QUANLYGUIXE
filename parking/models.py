
from django.conf import settings
from django.db import models


class Customer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="parking_customer",
    )
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name


class Vehicle(models.Model):
    VEHICLE_TYPES = [
        ("motorbike", "Xe máy"),
        ("car", "Ô tô"),
        ("electric_bike", "Xe máy điện"),
        ("electric_car", "Ô tô điện"),
        ("bicycle", "Xe đạp"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="vehicles"
    )
    license_plate = models.CharField(max_length=20, unique=True)
    vehicle_type = models.CharField(
        max_length=30,
        choices=VEHICLE_TYPES
    )
    qr_code = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.license_plate


class ParkingTicket(models.Model):
    TICKET_TYPES = [
        ("daily", "Vé ngày"),
        ("weekly", "Vé tuần"),
        ("monthly", "Vé tháng"),
    ]

    STATUS_CHOICES = [
        ("inside", "Đang trong bãi"),
        ("completed", "Đã ra khỏi bãi"),
    ]

    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name="parking_tickets"
    )
    ticket_type = models.CharField(
        max_length=20,
        choices=TICKET_TYPES
    )
    entry_time = models.DateTimeField(auto_now_add=True)
    exit_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="inside"
    )

    def __str__(self):
        return f"{self.vehicle.license_plate} - {self.entry_time}"
