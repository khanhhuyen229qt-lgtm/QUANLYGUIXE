
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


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

class ParkingZone(models.Model):
    zone_name= models.CharField(max_length=50,unique=True)
    vehicle_type =models.CharField(max_length=30,choices=Vehicle.VEHICLE_TYPES)
    description = models.CharField(max_length=300,blank=True)
    is_active = models.BooleanField(default=True)
    is_subscription_zone=models.BooleanField(default=False)
    def __str__(self):
        return self.zone_name

class ParkingSlot(models.Model):
    SLOT_CHOICES = [
        ("available", "Trống"),
        ("occupied", "Có xe"),
        ("maintenance", "Bảo trì"),
    ]

    zone= models.ForeignKey(
        ParkingZone,
        on_delete=models.CASCADE,
        related_name="slots"
    )
    code = models.CharField(max_length=20)
    status = models.CharField(
        max_length=20,
        choices=SLOT_CHOICES,
        default="available",
    )

    row=models.PositiveSmallIntegerField(null=True,blank=True)
    col=models.PositiveSmallIntegerField(null=True,blank=True)
    class Meta:
        unique_together = ("zone", "code")
        ordering = ["zone", "code"]
        constraints = [models.UniqueConstraint(fields=["row", "col"], name="unique_slot-position")]
    def __str__(self):
        return f"{self.zone.zone_name} - {self.code}"


class SubscriptionPlan(models.Model):
    PLAN_TYPES = [("weekly", "Thẻ tuần"), ("monthly", "Thẻ tháng")]

    name = models.CharField(max_length=100)
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPES)
    vehicle_type = models.CharField(max_length=30, choices=Vehicle.VEHICLE_TYPES)
    duration_days = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} · {self.get_vehicle_type_display()} · {self.price:,.0f}đ"

class Subscription(models.Model):
    STATUS_CHOICES = [("active", "Đang hiệu lực"), ("cancelled", "Đã hủy")]

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    price_paid = models.DecimalField(max_digits=10, decimal_places=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-end_date"]

    def __str__(self):
        return f"{self.vehicle.license_plate}: {self.start_date} → {self.end_date}"

    @classmethod
    @transaction.atomic
    def register(cls, vehicle, plan):
        today = timezone.localdate()
        last = (cls.objects.select_for_update()
                .filter(vehicle=vehicle, status="active", end_date__gte=today)
                .order_by("-end_date").first())
        start = last.end_date + timedelta(days=1) if last else today
        end = start + timedelta(days=plan.duration_days - 1)
        return cls.objects.create(vehicle=vehicle, plan=plan, start_date=start,
                                  end_date=end, price_paid=plan.price)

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
    entry_time = models.DateTimeField(default=timezone.now)
    exit_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="inside"
    )
    slot = models.ForeignKey(
        ParkingSlot,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="tickets"
    )
    subscription = models.ForeignKey(
        Subscription,
        null=True,
        blank=True,
        on_delete=models.SET_NULL, related_name="tickets")
    def __str__(self):
        return f"{self.vehicle.license_plate} - {self.entry_time}"
