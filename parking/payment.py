from decimal import Decimal
from math import ceil
from urllib.parse import quote

from django.contrib import messages
from django.utils import timezone

from .models import ParkingTicket
from .services import check_out

# ===================== CẤU HÌNH GIÁ & TÀI KHOẢN QR =====================
BANK_ID = "MB"              # Mã ngân hàng (MB, VCB, TCB, BIDV, ACB...)
ACCOUNT_NO = "0123456789"   # Số tài khoản nhận tiền
ACCOUNT_NAME = "BAI XE PARKLY"

HOURLY_RATE = {             # Khớp với Vehicle.VEHICLE_TYPES trong parking/models.py
    "motorbike": Decimal("3000"),
    "electric_bike": Decimal("3000"),
    "car": Decimal("20000"),
    "electric_car": Decimal("20000"),
    "bicycle": Decimal("2000"),
}
DEFAULT_HOURLY_RATE = Decimal("3000")
OVERNIGHT_PENALTY = Decimal("200000")  # Phạt 200.000đ mỗi đêm qua mốc 00:00
# =====================================================================


def money(value):
    return f"{int(value):,}".replace(",", ".")


def build_vietqr_url(amount, memo):
    return (
        f"https://img.vietqr.io/image/{BANK_ID}-{ACCOUNT_NO}-compact2.png"
        f"?amount={int(amount)}&addInfo={quote(memo[:50])}&accountName={quote(ACCOUNT_NAME)}"
    )


def calculate_bill(ticket, exit_time=None):
    """Tính tiền cho 1 vé đang 'inside'. Chỉ đọc, không ghi vào DB."""
    exit_time = timezone.localtime(exit_time or timezone.now())
    entry_time = timezone.localtime(ticket.entry_time)
    minutes = max((exit_time - entry_time).total_seconds() / 60, 0)

    bill = {
        "entry": entry_time,
        "exit": exit_time,
        "duration_text": f"{int(minutes // 60)} giờ {int(minutes % 60)} phút",
    }

    # Kiểm tra vé tuần/tháng/VIP còn hiệu lực hay không
    sub = ticket.subscription
    is_pass = ticket.ticket_type != "daily"
    days_left = (sub.end_date - exit_time.date()).days if sub else None
    is_expired = is_pass and (
        (sub is not None and (sub.status != "active" or days_left < 0))
    )

    # Khách thẻ tuần/tháng/VIP còn hạn: ghi nhận giờ vào/ra, phí = 0đ
    if is_pass and not is_expired:
        bill.update(
            kind="vip",
            amount=Decimal("0"),
            amount_text="0",
            plan_name=sub.plan.name if sub else ticket.get_ticket_type_display(),
            end_date=sub.end_date if sub else None,
            days_left=days_left,
            expired=False,
            qr_url=None,
        )
        return bill

    # Khách vãng lai (hoặc thẻ đã hết hạn): số giờ (làm tròn lên) x đơn giá + phạt qua đêm
    hours = max(1, ceil(minutes / 60))
    nights = max(0, (exit_time.date() - entry_time.date()).days)
    rate = HOURLY_RATE.get(ticket.vehicle.vehicle_type, DEFAULT_HOURLY_RATE)
    parking_fee = rate * hours
    overnight_fee = OVERNIGHT_PENALTY * nights
    amount = parking_fee + overnight_fee
    memo = f"PARKLY {ticket.vehicle.license_plate}"

    bill.update(
        kind="walkin",
        expired_pass=is_expired,
        expired_date=sub.end_date if (is_expired and sub) else None,
        hours=hours,
        nights=nights,
        rate_text=money(rate),
        parking_fee_text=money(parking_fee),
        overnight_fee_text=money(overnight_fee),
        amount=amount,
        amount_text=money(amount),
        memo=memo,
        qr_url=build_vietqr_url(amount, memo) if amount > 0 else None,
    )
    return bill


def handle_pay(request, vehicle):
    """Xử lý nút 'Thanh toán & cho xe ra': tính tiền rồi gọi check_out của nhóm."""
    ticket = (
        ParkingTicket.objects.select_related("slot", "subscription__plan", "vehicle")
        .filter(vehicle=vehicle, status="inside")
        .order_by("-entry_time")
        .first()
    )
    if ticket is None:
        messages.error(request, "Xe này hiện không có lượt gửi đang hoạt động.")
        return

    bill = calculate_bill(ticket)
    check_out(ticket)  # Đổi trạng thái vé -> completed, ghi exit_time và trả chỗ đỗ về available

    plate = vehicle.license_plate
    if bill["kind"] == "vip":
        messages.success(
            request,
            f"Xe {plate} ({bill['plan_name']}) đã ra bãi. Đã ghi nhận giờ ra, không thu tiền.",
        )
    else:
        messages.success(
            request,
            f"Đã thu {bill['amount_text']}đ của xe {plate}. Xe đã ra khỏi bãi.",
        )