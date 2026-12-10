from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from parking.models import Customer, ParkingTicket, Vehicle
from .roles import STAFF_GROUP


class PlateLookupTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="staff")
        self.user.groups.add(Group.objects.get_or_create(name=STAFF_GROUP)[0])
        self.client.force_login(self.user)
        self.url = reverse("dashboard:staff_scan")
        self.vehicle = Vehicle.objects.create(
            customer=Customer.objects.create(full_name="An", phone="0900000000"),
            license_plate="59A-123.45", vehicle_type="car", qr_code="qr1",
        )

    def test_inside_without_assigned_slot(self):
        ParkingTicket.objects.create(vehicle=self.vehicle, ticket_type="daily")
        result = self.client.get(self.url, {"plate": "59a 12345"})
        self.assertContains(result, "Chưa có thông tin ô đỗ")
        self.assertContains(result, "Giờ vào")

    def test_departed_vehicle(self):
        ParkingTicket.objects.create(vehicle=self.vehicle, ticket_type="daily", status="completed")
        result = self.client.get(self.url, {"plate": "59a12345"})
        self.assertContains(result, "hiện không ở trong bãi")

    def test_unknown_plate(self):
        self.assertContains(self.client.get(self.url, {"plate": "99A12345"}), "Không tìm thấy")

    def test_ambiguous_plate(self):
        Vehicle.objects.create(customer=self.vehicle.customer, license_plate="59A12345",
                               vehicle_type="car", qr_code="qr2")
        result = self.client.get(self.url, {"plate": "59a12345"})
        self.assertContains(result, "Chọn biển số")
        selected = self.client.get(self.url, {"plate": "59a12345", "vehicle": str(self.vehicle.pk)})
        self.assertContains(selected, "hiện không ở trong bãi")

    def test_role_required(self):
        self.user.groups.clear()
        self.assertEqual(self.client.get(self.url, {"plate": "59a12345"}).status_code, 403)
