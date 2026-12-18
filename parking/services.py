from django.db import transaction
from django.utils import timezone
from collections import deque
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

class InvalidMove(Exception):
    """Báo lỗi khi không thể chuyển xe sang ô mới."""

@transaction.atomic
def move_ticket(ticket_id, new_slot_id):
    ticket=ParkingTicket.objects.filter(id=ticket_id,status="inside").first()
    if ticket is None:
        raise InvalidMove("vé ko còn trong bãi")

    new_slot=ParkingSlot.objects.filter(id=new_slot_id).first()
    if new_slot is None:
        raise InvalidMove("Ô đích không tồn tại")

    if new_slot.status != "available":
        raise InvalidMove("Ô mới không trống")
    if not new_slot.zone.is_active:
        raise InvalidMove("Ô này hiện không hoạt động")
    if new_slot.zone.vehicle_type != ticket.vehicle.vehicle_type:
        raise InvalidMove("Ô này không dành cho loại xe này ")
    if new_slot.zone.is_subscription_zone and ticket.subscription is None:
        raise InvalidMove("khu này dành cho xe có thẻ tuần/thang ")

    old_slot=ticket.slot

    ticket.slot = new_slot
    ticket.save(update_fields=["slot"])

    new_slot.status = "occupied"
    new_slot.save(update_fields=["status"])

    if old_slot is not None:
        old_slot.status = "available"
        old_slot.save(update_fields=["status"])

    return ticket


def tim_duong(matran,start,target):
    if not matran:
        return None

    r,c=start
    if r<0 or r>len(matran)-1 or c<0 or c>len(matran[0])-1:
        return None

    if matran[r][c] != None:
        return None

    cac_huong=((1,0),(-1,0),(0,1),(0,-1))
    hang_doi=deque([start])
    prev={start:None}

    while hang_doi:
        r,c=hang_doi.popleft()
        for dr,dc in cac_huong:
            nr,nc = r+dr,c+dc
            if 0>nr or nr>len(matran)-1 or 0>nc or nc>len(matran[0])-1:
                continue
            elif (nr,nc) in prev:
                continue
            elif matran[nr][nc] is not None and (nr,nc) != target:
                continue
            else:
                prev[(nr,nc)]=(r,c)
                if (nr,nc)==target:
                    duong=[]
                    cur=target
                    while cur is not None:
                        duong.append(cur)
                        cur=prev[cur]
                    duong.reverse()
                    return duong
                hang_doi.append((nr,nc))

    return None