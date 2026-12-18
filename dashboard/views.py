from datetime import timedelta
import re

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.decorators import method_decorator
from django.views import View
from parking.services import NoSlotAvailable, check_in, check_out, InvalidMove, move_ticket, tim_duong
from django.db.models import Prefetch

from parking.models import Customer, ParkingTicket, Vehicle,Subscription,SubscriptionPlan,ParkingSlot,ParkingZone
from .forms import CustomerRegistrationForm, SubscriptionForm
from .roles import ADMIN_GROUP, CUSTOMER_GROUP, STAFF_GROUP, user_role

# --- PAYMENT (Đạt): bắt đầu ---
from parking.payment import calculate_bill, handle_pay
# --- PAYMENT (Đạt): kết thúc ---

CONG_VAO=(0,0)

def role_home(role):
    if role == CUSTOMER_GROUP:
        return "dashboard:customer_portal"
    if role in (ADMIN_GROUP, STAFF_GROUP):
        return "dashboard:index"
    return "dashboard:login"


@never_cache
@ensure_csrf_cookie
def login_view(request):
    current_role = user_role(request.user)
    if current_role:
        return redirect(role_home(current_role))

    if request.method == "POST":
        username = request.POST.get(
            "login_identifier", request.POST.get("username", "")
        ).strip()
        phone_username = re.sub(r"[\s().-]", "", username)
        login_names = [username]
        if re.fullmatch(r"\+?\d{9,15}", phone_username):
            login_names.insert(0, phone_username)
            digits = phone_username.lstrip("+")
            if digits.startswith("84") and len(digits) == 11:
                local_number = "0" + digits[2:]
                login_names.extend((local_number, "+" + digits))
            elif digits.startswith("0") and len(digits) == 10:
                international_number = "+84" + digits[1:]
                login_names.extend((international_number, "84" + digits[1:]))

            linked_customer = Customer.objects.filter(
                phone__in=list(dict.fromkeys(login_names))
            ).first()
            if linked_customer and linked_customer.user_id:
                login_names.append(linked_customer.user.get_username())

        user = None
        for login_name in dict.fromkeys(login_names):
            user = authenticate(
                request,
                username=login_name,
                password=request.POST.get(
                    "login_secret", request.POST.get("password", "")
                ),
            )
            if user:
                break
        role = user_role(user) if user else None
        if role:
            login(request, user)
            return redirect(role_home(role))
        messages.error(
            request,
            "Thông tin đăng nhập không đúng hoặc tài khoản chưa được phân quyền.",
        )

    return render(request, "dashboard/login.html")


@never_cache
@ensure_csrf_cookie
def register_customer(request):
    current_role = user_role(request.user)
    if current_role:
        return redirect(role_home(current_role))

    form = CustomerRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            created_user = form.save()
        except ValidationError as error:
            form.add_error(None, error)
        else:
            user = authenticate(
                request,
                username=form.cleaned_data["phone"],
                password=form.cleaned_data["password"],
            )
            if user:
                login(request, user)
                return redirect("dashboard:customer_portal")
            messages.success(
                request,
                "Đăng ký thành công. Hãy đăng nhập bằng số điện thoại và mật khẩu vừa tạo.",
            )
            return redirect("dashboard:login")

    return render(request, "dashboard/register.html", {"form": form})


def csrf_failure(request, reason=""):
    refreshable_paths = {"/login/", "/register/", "/staff/scan/"}
    if request.path in refreshable_paths:
        messages.warning(
            request,
            "Trang đăng nhập đã hết hạn. Trang đã được tải lại; vui lòng gửi biểu mẫu lần nữa.",
        )
        return redirect(request.path)
    return HttpResponseForbidden(
        "Yêu cầu đã hết hạn hoặc không hợp lệ. Hãy tải lại trang rồi thử lại."
    )


@login_required(login_url="dashboard:login")
def index(request):
    role = user_role(request.user)
    if role not in (ADMIN_GROUP, STAFF_GROUP):
        if role == CUSTOMER_GROUP:
            return redirect("dashboard:customer_portal")
        return HttpResponseForbidden("Tài khoản chưa được cấp quyền truy cập.")

    now = timezone.now()
    start_of_day = timezone.localtime(now).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_of_next_day = start_of_day + timedelta(days=1)
    context = {
        "inside_count": ParkingTicket.objects.filter(status="inside").count(),
        "customer_count": Customer.objects.count(),
        "today_count": ParkingTicket.objects.filter(
            entry_time__gte=start_of_day,
            entry_time__lt=start_of_next_day,
        ).count(),
        "recent_tickets": ParkingTicket.objects.order_by("-entry_time")[:8],
        "today": timezone.localdate(),
        "user_role": "Quản trị viên" if role == ADMIN_GROUP else "Nhân viên",
        "is_admin": role == ADMIN_GROUP,
        "can_scan": True,
    }
    return render(request, "dashboard/index.html", context)


@login_required(login_url="dashboard:login")
def customer_portal(request):
    if user_role(request.user) != CUSTOMER_GROUP:
        return redirect(role_home(user_role(request.user)))

    customer = Customer.objects.filter(user=request.user).first()
    if customer is None:
        return render(request, "dashboard/customer_portal.html", {"customer": None})

    vehicles = list(customer.vehicles.all())
    for vehicle in vehicles:
        vehicle.is_currently_parked = ParkingTicket.objects.filter(vehicle=vehicle, status="inside").exists()
        vehicle.latest_ticket = ParkingTicket.objects.select_related("slot__zone").filter(vehicle=vehicle).order_by("-entry_time").first()
        if vehicle.is_currently_parked:
            vehicle.parking_status_label = "Đang gửi trong bãi"
        elif vehicle.latest_ticket:
            vehicle.parking_status_label = "Đã ra khỏi bãi"
        else:
            vehicle.parking_status_label = "Chưa có lượt gửi"

    tickets = ParkingTicket.objects.select_related("slot__zone").filter(vehicle__customer=customer).order_by("-entry_time")[:50]
    return render(
        request,
        "dashboard/customer_portal.html",
        {"customer": customer, "vehicles": vehicles, "tickets": tickets},
    )


# @login_required(login_url="dashboard:login")
# @never_cache
# def staff_scan(request):
#     role = user_role(request.user)
#     if role not in (ADMIN_GROUP, STAFF_GROUP):
#         return HttpResponseForbidden("Bạn không có quyền quét mã xe.")
#
#     vehicle = None
#     active_tickets = []
#     latest_ticket = None
#     scan_error = None
#     scanned_code = ""
#     if request.method == "GET":
#         scanned_code = request.session.pop("staff_scan_qr_code", "")
#
#     if request.method == "POST":
#         scanned_code = request.POST.get("qr_code", "").strip()[:255]
#         if not scanned_code:
#             scan_error = "Không đọc được mã QR. Hãy thử quét lại hoặc nhập mã xe."
#         else:
#             vehicle = Vehicle.objects.filter(qr_code=scanned_code).first()
#             if vehicle is None:
#                 scan_error = "Không tìm thấy xe có mã QR này."
#             else:
#                 active_ticket = ParkingTicket.objects.filter(
#                     vehicle=vehicle, status="inside"
#                 ).order_by("-entry_time").first()
#                 action = request.POST.get("action", "lookup")
#
#                 if action == "entry":
#                     ticket_type = request.POST.get("ticket_type", "")
#                     valid_ticket_types = dict(ParkingTicket.TICKET_TYPES)
#                     if active_ticket:
#                         messages.error(request, "Xe này đang ở trong bãi rồi.")
#                     elif ticket_type not in valid_ticket_types:
#                         messages.error(request, "Vui lòng chọn loại vé hợp lệ.")
#                     else:
#                         ParkingTicket.objects.create(
#                             vehicle=vehicle,
#                             ticket_type=ticket_type,
#                             status="inside",
#                         )
#                         messages.success(
#                             request,
#                             f"Đã ghi nhận xe {vehicle.license_plate} vào bãi.",
#                         )
#                     request.session["staff_scan_qr_code"] = scanned_code
#                     return redirect("dashboard:staff_scan")
#
#                 if action == "exit":
#                     if not active_ticket:
#                         messages.error(request, "Xe này hiện không có lượt gửi đang hoạt động.")
#                     else:
#                         active_ticket.status = "completed"
#                         active_ticket.exit_time = timezone.now()
#                         active_ticket.save(update_fields=["status", "exit_time"])
#                         messages.success(
#                             request,
#                             f"Đã ghi nhận xe {vehicle.license_plate} ra khỏi bãi.",
#                         )
#                     request.session["staff_scan_qr_code"] = scanned_code
#                     return redirect("dashboard:staff_scan")
#
#                 if action not in ("lookup", "entry", "exit"):
#                     scan_error = "Thao tác không hợp lệ."
#
#                 active_tickets = ParkingTicket.objects.filter(
#                     vehicle=vehicle, status="inside"
#                 ).order_by("-entry_time")
#                 latest_ticket = ParkingTicket.objects.filter(
#                     vehicle=vehicle
#                 ).order_by("-entry_time").first()
#     elif scanned_code:
#         vehicle = Vehicle.objects.filter(qr_code=scanned_code).first()
#         if vehicle:
#             active_tickets = ParkingTicket.objects.filter(
#                 vehicle=vehicle, status="inside"
#             ).order_by("-entry_time")
#             latest_ticket = ParkingTicket.objects.filter(
#                 vehicle=vehicle
#             ).order_by("-entry_time").first()
#
#     if active_tickets:
#         parking_status = "Đang gửi trong bãi"
#         parking_status_class = "inside"
#     elif latest_ticket:
#         parking_status = "Đã ra khỏi bãi"
#         parking_status_class = "completed"
#     elif vehicle:
#         parking_status = "Chưa có lượt gửi"
#         parking_status_class = "unknown"
#     else:
#         parking_status = ""
#         parking_status_class = "unknown"
#
#     return render(
#         request,
#         "dashboard/staff_scan.html",
#         {
#             "vehicle": vehicle,
#             "active_tickets": active_tickets,
#             "latest_ticket": latest_ticket,
#             "parking_status": parking_status,
#             "parking_status_class": parking_status_class,
#             "ticket_types": ParkingTicket.TICKET_TYPES,
#             "scan_error": scan_error,
#             "scanned_code": scanned_code,
#             "user_role": "Quản trị viên" if role == ADMIN_GROUP else "Nhân viên",
#         },
#     )
#

@login_required(login_url="dashboard:login")
@require_POST
def logout_view(request):
    logout(request)
    return redirect("dashboard:login")


class StaffRequiredMixin(LoginRequiredMixin):
    login_url = "dashboard:login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            role = user_role(request.user)
            if role not in (ADMIN_GROUP, STAFF_GROUP):
                return HttpResponseForbidden("Bạn không có quyền quét mã xe.")
            self.role = role
        return super().dispatch(request, *args, **kwargs)

class CustomerRequireMixin(LoginRequiredMixin):
    login_url = "dashboard:login"
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            role=user_role(request.user)
            if role not in (CUSTOMER_GROUP):
                return HttpResponseForbidden("Trang này cho khách hàng")
            self.role = role
        return super().dispatch(request, *args, **kwargs)

@method_decorator(never_cache, name="dispatch")
class StaffScanView(StaffRequiredMixin, View):
    template_name = "dashboard/staff_scan.html"

    def get(self, request):
        if "plate" in request.GET:
            plate = request.GET["plate"].strip()
            context = {"plate": plate, "user_role": "Quản trị viên" if self.role == ADMIN_GROUP else "Nhân viên"}
            compact = re.sub(r"[.\s-]", "", plate)
            if not re.fullmatch(r"[A-Za-z0-9]{1,20}", compact) or len(plate) > 40:
                context["scan_error"] = "Vui lòng nhập biển số hợp lệ."
            else:
                pattern = r"^[.\s-]*" + r"[.\s-]*".join(compact) + r"[.\s-]*$"
                matches = list(Vehicle.objects.filter(license_plate__iregex=pattern)
                               .only("license_plate").order_by("license_plate"))
                selected = next((v for v in matches if str(v.pk) == request.GET.get("vehicle")), None)
                if len(matches) == 1:
                    selected = matches[0]
                if selected:
                    context["plate_vehicle"] = selected
                    context["inside_ticket"] = ParkingTicket.objects.select_related("slot__zone").filter(
                        vehicle=selected, status="inside"
                    ).order_by("-entry_time").first()
                elif matches:
                    context["plate_choices"] = matches
                else:
                    context["scan_error"] = "Không tìm thấy xe đăng ký với biển số này."
            return render(request, self.template_name, context)
        scanned_code = request.session.pop("staff_scan_qr_code", "")
        return self.render_page(request, scanned_code=scanned_code)

    def post(self, request):
        scanned_code = request.POST.get("qr_code", "").strip()[:255]
        action = request.POST.get("action", "lookup")

        if not scanned_code:
            return self.render_page(
                request,
                scan_error="Không đọc được mã QR. Hãy thử quét lại hoặc nhập mã xe.",
            )

        vehicle = Vehicle.objects.filter(qr_code=scanned_code).first()
        if vehicle is None:
            return self.render_page(request, scanned_code=scanned_code)

        if action == "entry":
            self._handle_entry(request, vehicle)
        elif action == "exit":
            self._handle_exit(request, vehicle)
        # --- PAYMENT (Đạt): bắt đầu ---
        elif action == "pay":
            handle_pay(request, vehicle)
        # --- PAYMENT (Đạt): kết thúc ---
        elif action == "lookup":
            return self.render_page(request, scanned_code=scanned_code)
        else:
            return self.render_page(
                request, scanned_code=scanned_code, scan_error="Thao tác không hợp lệ."
            )

        request.session["staff_scan_qr_code"] = scanned_code
        return redirect("dashboard:staff_scan")

    def render_page(self, request, scanned_code="", scan_error=None):
        vehicle = None
        active_tickets = []
        latest_ticket = None

        if scanned_code:
            vehicle = Vehicle.objects.filter(qr_code=scanned_code).first()
            if vehicle is None and scan_error is None:
                scan_error = "Không tìm thấy xe có mã QR này."

        if vehicle:
            tickets = ParkingTicket.objects.select_related("slot__zone").filter(
                vehicle=vehicle
            )
            active_tickets = tickets.filter(status="inside").order_by("-entry_time")
            latest_ticket = tickets.order_by("-entry_time").first()
            # --- PAYMENT (Đạt): bắt đầu ---
            for t in active_tickets:
                t.bill = calculate_bill(t)
            # --- PAYMENT (Đạt): kết thúc ---

        if active_tickets:
            parking_status, parking_status_class = "Đang gửi trong bãi", "inside"
        elif latest_ticket:
            parking_status, parking_status_class = "Đã ra khỏi bãi", "completed"
        elif vehicle:
            parking_status, parking_status_class = "Chưa có lượt gửi", "unknown"
        else:
            parking_status, parking_status_class = "", "unknown"

        return render(
            request,
            self.template_name,
            {
                "vehicle": vehicle,
                "active_tickets": active_tickets,
                "latest_ticket": latest_ticket,
                "parking_status": parking_status,
                "parking_status_class": parking_status_class,
                "ticket_types": ParkingTicket.TICKET_TYPES,
                "scan_error": scan_error,
                "scanned_code": scanned_code,
                "user_role": "Quản trị viên" if self.role == ADMIN_GROUP else "Nhân viên",
            },
        )

    def _handle_entry(self, request, vehicle):
        if ParkingTicket.objects.filter(vehicle=vehicle, status="inside").exists():
            messages.error(request, "Xe này đang ở trong bãi rồi.")
            return
        try:
            ticket = check_in(vehicle)
        except NoSlotAvailable as error:
            messages.error(request, str(error))
        else:
            messages.success(
                request,
                f"Xe {vehicle.license_plate} vào bãi ({ticket.get_ticket_type_display()}) "
                f"tại {ticket.slot.zone.zone_name} - chỗ {ticket.slot.code}.",
            )

    def _handle_exit(self, request, vehicle):
        ticket = (
            ParkingTicket.objects.select_related("slot")
            .filter(vehicle=vehicle, status="inside")
            .order_by("-entry_time")
            .first()
        )
        if ticket is None:
            messages.error(request, "Xe này hiện không có lượt gửi đang hoạt động.")
            return
        check_out(ticket)
        messages.success(request, f"Đã ghi nhận xe {vehicle.license_plate} ra khỏi bãi.")



class SubscriptionRegisterView(StaffRequiredMixin, View):
    template_name = "dashboard/subscriptions.html"

    def get(self, request):
        return self.render_page(request, SubscriptionForm())

    def post(self, request):
        form = SubscriptionForm(request.POST)
        if form.is_valid():
            sub = Subscription.register(form.cleaned_data["vehicle"], form.cleaned_data["plan"])
            messages.success(
                request,
                f"Đã đăng ký {sub.plan.name} cho xe {sub.vehicle.license_plate}: "
                f"{sub.start_date:%d/%m/%Y} → {sub.end_date:%d/%m/%Y}.",
            )
            return redirect("dashboard:subscriptions")
        return self.render_page(request, form)

    def render_page(self, request, form):
        recent = Subscription.objects.select_related("vehicle", "plan")[:30]
        return render(request, self.template_name, {
            "form": form,
            "subscriptions": recent,
            "today": timezone.localdate(),
            "user_role": "Quản trị viên" if self.role == ADMIN_GROUP else "Nhân viên",
            "is_admin": self.role == ADMIN_GROUP,
            "can_scan": True,
        })

class Parkinglotdatamixin:

    def lay_cac_khu(self):
        ve_dang_do = (
            ParkingTicket.objects.filter(status="inside")
            .select_related("vehicle__customer")
            .order_by("-entry_time")
        )

        cac_slot = ParkingSlot.objects.prefetch_related(
            Prefetch(
                "tickets",
                queryset=ve_dang_do,
                to_attr="current_tickets"
            )
        )

        zones = list(
            ParkingZone.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch("slots", queryset=cac_slot, to_attr="slots_list")
            )
            .order_by("zone_name")
        )

        for zone in zones:
            for slot in zone.slots_list:
                slot.zone=zone
                if slot.current_tickets:
                    slot.ticket = slot.current_tickets[0]
                else:
                    slot.ticket = None

            zone.total = len(zone.slots_list)
            zone.occupied_count = sum(
                1 for s in zone.slots_list if s.ticket is not None
            )

        return zones
    def dung_ma_tran(self,zones):
        cac_slot=[]
        for zone in zones:
            for slot in zone.slots_list:
                if slot.row is not None and slot.col is not None:
                    cac_slot.append(slot)

        if not cac_slot:
            return []
        so_hang = max(s.row for s in cac_slot) + 2
        so_cot = max(s.col for s in cac_slot) + 2

        matran=[]
        for i in range(so_hang):
            mot_hang=[]
            for j in range(so_cot):
                mot_hang.append(None)
            matran.append(mot_hang)

        for slot in cac_slot:
            matran[slot.row][slot.col]=slot

        return matran



class parkinglotlayoutView(StaffRequiredMixin,Parkinglotdatamixin ,View):
    template_name = "dashboard/parking_lot_layout.html"

    def get(self, request):
        zones = self.lay_cac_khu()
        matran=self.dung_ma_tran(zones)

        return render(request, self.template_name, {
            "zones": zones,
            "matran": matran,
            "user_role": "Quản trị viên" if self.role == ADMIN_GROUP else "Nhân viên",
            "is_admin": self.role == ADMIN_GROUP,
            "can_scan": True,
            "today": timezone.localdate(),
        })

class MoveTicketView(StaffRequiredMixin, View):
    def post(self, request):
        ticket_id=request.POST.get("ticket_id")
        slot_id=request.POST.get("slot_id")

        try:
            move_ticket(ticket_id,slot_id)
        except InvalidMove as error:
            messages.error(request, str(error))
        except (ValueError, ValidationError):
            messages.error(request, "Dữ liệu không hợp lệ.")
        else:
            messages.success(request, "Đã chuyển xe sang ô mới.")

        return redirect("dashboard:parkinglotlayout")

class CustomerParkingGuideView(Parkinglotdatamixin,CustomerRequireMixin,View):
    template_name = "dashboard/customer_parking_guide.html"

    def get(self, request):
        ticket = (
            ParkingTicket.objects.filter(
                status="inside",
                vehicle__customer__user=request.user,
                slot__isnull=False,
            )
            .select_related("slot__zone")
            .first()
        )
        zones = self.lay_cac_khu()
        matran = self.dung_ma_tran(zones)

        duong_di = None
        slot_id = None
        if ticket:
            slot_id = ticket.slot.id
            duong_di = tim_duong(matran, CONG_VAO,
                                 (ticket.slot.row, ticket.slot.col))

        ban_do = self.dung_ban_do(matran, slot_id)

        if duong_di:
            for r, c in duong_di:
                if ban_do[r][c] == "duong":
                    ban_do[r][c] = "duong_di"

        return render(request, self.template_name, {
            "ban_do": ban_do,
            "ticket": ticket,
            "co_duong": duong_di is not None,
        })

    def dung_ban_do(self, matran, my_slot_id):
        ban_do = []
        for hang in matran:
            mot_hang = []
            for slot in hang:
                if slot is None:
                    mot_hang.append("duong")
                elif slot.id == my_slot_id:
                    mot_hang.append("cua_toi")
                elif slot.ticket is not None:
                    mot_hang.append("co_xe")
                elif slot.status == "maintenance":
                    mot_hang.append("bao_tri")
                else:
                    mot_hang.append("trong")
            ban_do.append(mot_hang)
        return ban_do