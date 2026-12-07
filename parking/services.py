from django.db import transaction
from django.utils import timezone

from .models import ParkingSlot, ParkingTicket,Subscription,SubscriptionPlan


class NoSlotAvailable(Exception):
    """Báo lỗi khi không còn chỗ trống phù hợp."""


@transaction.atomic
def check_in(vehicle, zone=None):
    subscription = get_active_subscription(vehicle)

    slots = ParkingSlot.objects.select_for_update().filter(
        status="available",
        zone__is_active=True,
        zone__vehicle_type=vehicle.vehicle_type,
    )
    if zone is not None:
        slots = slots.filter(zone=zone)
    slots = slots.order_by("zone__zone_name", "code")

    if subscription:
        slot = (slots.filter(zone__is_subscription_zone=True).first()
                or slots.filter(zone__is_subscription_zone=False).first())
        ticket_type = subscription.plan.plan_type
    else:
        slot = slots.filter(zone__is_subscription_zone=False).first()
        ticket_type = "daily"

    if slot is None:
        raise NoSlotAvailable("Hết chỗ trống cho loại xe này.")

    slot.status = "occupied"
    slot.save(update_fields=["status"])

    return ParkingTicket.objects.create(
        vehicle=vehicle, ticket_type=ticket_type, status="inside",
        slot=slot, subscription=subscription,
    )

@transaction.atomic
def check_out(ticket):
    ticket.status = "completed"
    ticket.exit_time = timezone.now()
    ticket.save(update_fields=["status", "exit_time"])

    slot = ticket.slot
    if slot is not None and slot.status == "occupied":
        slot.status = "available"
        slot.save(update_fields=["status"])
    return ticket

def get_active_subscription(vehicle):
    today = timezone.localdate()
    return (Subscription.objects.select_related("plan")
            .filter(vehicle=vehicle, status="active",
                    start_date__lte=today, end_date__gte=today)
            .order_by("-end_date").first())