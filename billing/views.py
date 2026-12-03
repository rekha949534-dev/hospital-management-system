from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import render, redirect
from django.utils import timezone
from django.shortcuts import get_object_or_404
from .models import HospitalExpense
from .forms import HospitalExpenseForm
from django.db.models import Q

from .services import get_department_bills
from .models import (
    PharmacySale,
    PharmacySalePayment,
    BillingRefund,
    BillingDiscount,
)

from hospital.models import Bill, Payment


ZERO = Decimal("0.00")
PAYMENT_METHODS = {"cash", "upi", "card", "bank", "other"}
DEPARTMENTS = {"hospital", "pathology", "radiology", "pharmacy"}


def get_billing_customer(request):
    """Return the logged-in user's active Hospital-product customer."""
    customer = getattr(request.user, "customer", None)
    if not customer:
        return None

    if not customer.products.filter(code="hospital", is_active=True).exists():
        return None

    return customer


def _money(value):
    """Safely convert a value to Decimal."""
    try:
        return Decimal(str(value or 0))
    except (InvalidOperation, TypeError, ValueError):
        return ZERO


def _bill_search(bill, search):
    search = search.lower()
    return any(
        search in str(bill.get(field) or "").lower()
        for field in ("bill_number", "patient_name", "patient_code")
    )


def _get_source_bills(customer):
    return get_department_bills(customer)



@login_required(login_url="login")
def billing_dashboard(request):
    from pathology.models import PathologyReceiptPayment
    from radiology.models import RadiologyPayment
    from .models import BillingSourcePayment

    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    today = timezone.localdate()
    bills = _get_source_bills(customer)

    # --------------------------------
    # BILLING SUMMARY
    # --------------------------------
    total_billing = sum(
        (_money(x.get("total_amount")) for x in bills),
        ZERO,
    )

    total_paid = sum(
        (_money(x.get("paid_amount")) for x in bills),
        ZERO,
    )

    total_due = sum(
        (_money(x.get("due_amount")) for x in bills),
        ZERO,
    )

    today_billing = sum(
        (
            _money(x.get("total_amount"))
            for x in bills
            if x.get("bill_date") == today
        ),
        ZERO,
    )

    # --------------------------------
    # TODAY'S ORIGINAL DEPARTMENT COLLECTION
    # --------------------------------
    hospital_collection = Payment.objects.filter(
        customer=customer,
        payment_date__date=today,
    ).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    pathology_collection = PathologyReceiptPayment.objects.filter(
        receipt__customer=customer,
        payment_date__date=today,
    ).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    radiology_collection = RadiologyPayment.objects.filter(
        customer=customer,
        payment_date__date=today,
    ).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    pharmacy_collection = PharmacySalePayment.objects.filter(
        customer=customer,
        payment_date__date=today,
    ).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    # --------------------------------
    # IPD, BLOOD BANK, EMERGENCY, OTHER
    # --------------------------------
    additional_collection = BillingSourcePayment.objects.filter(
        customer=customer,
        payment_date__date=today,
        source_module__in=[
            "ipd",
            "bloodbank",
            "emergency",
            "other",
        ],
    ).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    today_collection = (
        hospital_collection
        + pathology_collection
        + radiology_collection
        + pharmacy_collection
        + additional_collection
    )

    # --------------------------------
    # DEPARTMENT-WISE SUMMARY
    # --------------------------------
    department_summary = {}

    for bill in bills:
        department = bill.get("department") or "Other"

        summary = department_summary.setdefault(
            department,
            {
                "total": ZERO,
                "paid": ZERO,
                "due": ZERO,
                "count": 0,
            },
        )

        summary["total"] += _money(
            bill.get("total_amount")
        )

        summary["paid"] += _money(
            bill.get("paid_amount")
        )

        summary["due"] += _money(
            bill.get("due_amount")
        )

        summary["count"] += 1

    # --------------------------------
    # DASHBOARD CONTEXT
    # --------------------------------
    context = {
        "total_billing": total_billing,
        "today_billing": today_billing,
        "today_collection": today_collection,
        "total_paid": total_paid,
        "total_due": total_due,
        "total_bills": len(bills),
        "recent_bills": bills[:10],
        "department_summary": department_summary,
    }

    return render(
        request,
        "billing/dashboard.html",
        context,
    )


@login_required(login_url="login")
def all_bills(request):
    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    # Central Billing totals already include approved discounts.
    bills = _get_source_bills(customer)

    search = request.GET.get("q", "").strip()
    department = request.GET.get("department", "").strip().lower()
    status = request.GET.get("status", "").strip().upper()

    if search:
        bills = [
            bill for bill in bills
            if _bill_search(bill, search)
        ]

    if department:
        bills = [
            bill for bill in bills
            if str(bill.get("source_module", "")).lower() == department
        ]

    if status:
        bills = [
            bill for bill in bills
            if str(bill.get("status", "")).upper() == status
        ]

    return render(request, "billing/all_bills.html", {
        "bills": bills,
        "search": search,
        "selected_department": department,
        "selected_status": status,
    })

@login_required(login_url="login")
def patient_account_history(request):
    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    search = request.GET.get("q", "").strip()
    patient_bills = []

    if search:
        patient_bills = [
            bill for bill in _get_source_bills(customer)
            if (
                search.lower() in str(bill.get("patient_name") or "").lower()
                or search.lower() in str(bill.get("patient_code") or "").lower()
            )
        ]

    return render(request, "billing/patient_account_history.html", {
        "search": search,
        "patient_bills": patient_bills,
        "total_bills": len(patient_bills),
        "total_amount": sum((_money(x.get("total_amount")) for x in patient_bills), ZERO),
        "total_paid": sum((_money(x.get("paid_amount")) for x in patient_bills), ZERO),
        "total_due": sum((_money(x.get("due_amount")) for x in patient_bills), ZERO),
    })


@login_required(login_url="login")
def payment_collection(request):
    from pathology.models import (
        PathologyReceipt,
        PathologyReceiptPayment,
    )
    from radiology.models import (
        RadiologyBooking,
        RadiologyPayment,
    )
    from .models import (
        IPDCharge,
        BloodBankCharge,
        AdditionalServiceCharge,
        BillingSourcePayment,
    )

    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    all_bills = _get_source_bills(customer)

    due_bills = [
        bill for bill in all_bills
        if _money(bill.get("due_amount")) > ZERO
    ]

    selected_department = request.GET.get(
        "department", ""
    ).strip().lower()

    selected_id = request.GET.get(
        "source_id", ""
    ).strip()

    selected_bill = next(
        (
            bill for bill in due_bills
            if bill.get("source_module") == selected_department
            and str(bill.get("source_id")) == selected_id
        ),
        None,
    )

    if request.method == "POST":

        department = request.POST.get(
            "department", ""
        ).strip().lower()

        source_id = request.POST.get(
            "source_id", ""
        ).strip()

        method = request.POST.get(
            "payment_method", ""
        ).strip().lower()

        transaction_id = request.POST.get(
            "transaction_id", ""
        ).strip()

        remarks = request.POST.get(
            "remarks", ""
        ).strip()

        amount = _money(request.POST.get("amount"))

        bill_data = next(
            (
                bill for bill in all_bills
                if bill.get("source_module") == department
                and str(bill.get("source_id")) == source_id
            ),
            None,
        )

        error = None

        if department not in DEPARTMENTS or not bill_data:
            error = "Selected bill was not found."

        elif amount <= ZERO:
            error = "Enter a valid payment amount."

        elif amount > _money(bill_data.get("due_amount")):
            error = "Payment cannot be greater than the due amount."

        elif method not in PAYMENT_METHODS:
            error = "Select a valid payment method."

        if error:
            messages.error(request, error)

        else:
            try:
                with transaction.atomic():

                    # -----------------------------
                    # 1. HOSPITAL BILL
                    # -----------------------------
                    if department == "hospital":

                        source = Bill.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                        )

                        if amount > _money(source.due_amount):
                            raise ValueError(
                                "Bill due amount changed. Refresh and try again."
                            )

                        Payment.objects.create(
                            customer=customer,
                            bill=source,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                        )

                    # -----------------------------
                    # 2. PATHOLOGY
                    # -----------------------------
                    elif department == "pathology":

                        source = PathologyReceipt.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                        )

                        due = (
                            _money(source.total_amount)
                            - _money(source.discount)
                            - _money(source.paid_amount)
                        )

                        if amount > due:
                            raise ValueError(
                                "Receipt due amount changed. Refresh and try again."
                            )

                        PathologyReceiptPayment.objects.create(
                            receipt=source,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                        )

                        source.paid_amount = (
                            _money(source.paid_amount) + amount
                        )

                        net = (
                            _money(source.total_amount)
                            - _money(source.discount)
                        )

                        source.payment_status = (
                            "PAID"
                            if source.paid_amount >= net
                            else "PARTIAL"
                            if source.paid_amount > ZERO
                            else "DUE"
                        )

                        source.save(
                            update_fields=[
                                "paid_amount",
                                "payment_status",
                            ]
                        )

                    # -----------------------------
                    # 3. RADIOLOGY
                    # -----------------------------
                    elif department == "radiology":

                        source = RadiologyBooking.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                        )

                        if amount > _money(source.due_amount):
                            raise ValueError(
                                "Booking due amount changed. Refresh and try again."
                            )

                        RadiologyPayment.objects.create(
                            customer=customer,
                            booking=source,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                            payment_date=timezone.now(),
                            received_by=request.user,
                        )

                    # -----------------------------
                    # 4. PHARMACY
                    # -----------------------------
                    elif department == "pharmacy":

                        source = PharmacySale.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                        )

                        current_paid = (
                            PharmacySalePayment.objects.filter(
                                sale=source,
                                customer=customer,
                            ).aggregate(
                                total=Sum("amount")
                            )["total"] or ZERO
                        )

                        due = (
                            _money(source.total_amount)
                            - current_paid
                        )

                        if amount > due:
                            raise ValueError(
                                "Sale due amount changed. Refresh and try again."
                            )

                        PharmacySalePayment.objects.create(
                            customer=customer,
                            sale=source,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                        )

                        source.paid_amount = current_paid + amount

                        source.payment_status = (
                            "PAID"
                            if source.paid_amount >= _money(source.total_amount)
                            else "PARTIAL"
                            if source.paid_amount > ZERO
                            else "DUE"
                        )

                        source.save(
                            update_fields=[
                                "paid_amount",
                                "payment_status",
                            ]
                        )

                    # -----------------------------
                    # 5. IPD
                    # -----------------------------
                    elif department == "ipd":

                        source = IPDCharge.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                            is_billed=False,
                            hospital_bill__isnull=True,
                        )

                        current_paid = (
                            BillingSourcePayment.objects.filter(
                                customer=customer,
                                source_module="ipd",
                                source_id=source.pk,
                            ).aggregate(
                                total=Sum("amount")
                            )["total"] or ZERO
                        )

                        due = _money(source.amount) - current_paid

                        if amount > due:
                            raise ValueError(
                                "IPD charge due amount changed. Refresh and try again."
                            )

                        BillingSourcePayment.objects.create(
                            customer=customer,
                            source_module="ipd",
                            source_id=source.pk,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                            received_by=request.user,
                        )

                    # -----------------------------
                    # 6. BLOOD BANK
                    # -----------------------------
                    elif department == "bloodbank":

                        source = BloodBankCharge.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                            is_billed=False,
                            hospital_bill__isnull=True,
                        )

                        current_paid = (
                            BillingSourcePayment.objects.filter(
                                customer=customer,
                                source_module="bloodbank",
                                source_id=source.pk,
                            ).aggregate(
                                total=Sum("amount")
                            )["total"] or ZERO
                        )

                        due = _money(source.amount) - current_paid

                        if amount > due:
                            raise ValueError(
                                "Blood Bank charge due amount changed. Refresh and try again."
                            )

                        BillingSourcePayment.objects.create(
                            customer=customer,
                            source_module="bloodbank",
                            source_id=source.pk,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                            received_by=request.user,
                        )

                    # -----------------------------
                    # 7. EMERGENCY
                    # -----------------------------
                    elif department == "emergency":

                        source = AdditionalServiceCharge.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                            service_type="EMERGENCY",
                        )

                        current_paid = (
                            BillingSourcePayment.objects.filter(
                                customer=customer,
                                source_module="emergency",
                                source_id=source.pk,
                            ).aggregate(
                                total=Sum("amount")
                            )["total"] or ZERO
                        )

                        due = _money(source.amount) - current_paid

                        if amount > due:
                            raise ValueError(
                                "Emergency bill due amount changed. Refresh and try again."
                            )

                        BillingSourcePayment.objects.create(
                            customer=customer,
                            source_module="emergency",
                            source_id=source.pk,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                            received_by=request.user,
                        )

                        source.paid_amount = current_paid + amount

                        source.payment_status = (
                            "PAID"
                            if source.paid_amount >= _money(source.amount)
                            else "PARTIAL"
                            if source.paid_amount > ZERO
                            else "DUE"
                        )

                        source.save(
                            update_fields=[
                                "paid_amount",
                                "payment_status",
                            ]
                        )

                    # -----------------------------
                    # 8. OTHER SERVICES
                    # -----------------------------
                    elif department == "other":

                        source = AdditionalServiceCharge.objects.select_for_update().get(
                            pk=source_id,
                            customer=customer,
                            service_type="OTHER",
                        )

                        current_paid = (
                            BillingSourcePayment.objects.filter(
                                customer=customer,
                                source_module="other",
                                source_id=source.pk,
                            ).aggregate(
                                total=Sum("amount")
                            )["total"] or ZERO
                        )

                        due = _money(source.amount) - current_paid

                        if amount > due:
                            raise ValueError(
                                "Other service bill due amount changed. Refresh and try again."
                            )

                        BillingSourcePayment.objects.create(
                            customer=customer,
                            source_module="other",
                            source_id=source.pk,
                            amount=amount,
                            payment_method=method,
                            transaction_id=transaction_id,
                            remarks=remarks,
                            received_by=request.user,
                        )

                        source.paid_amount = current_paid + amount

                        source.payment_status = (
                            "PAID"
                            if source.paid_amount >= _money(source.amount)
                            else "PARTIAL"
                            if source.paid_amount > ZERO
                            else "DUE"
                        )

                        source.save(
                            update_fields=[
                                "paid_amount",
                                "payment_status",
                            ]
                        )

                messages.success(
                    request,
                    "Payment recorded successfully."
                )

            except (
                Bill.DoesNotExist,
                PathologyReceipt.DoesNotExist,
                RadiologyBooking.DoesNotExist,
                PharmacySale.DoesNotExist,
                IPDCharge.DoesNotExist,
                BloodBankCharge.DoesNotExist,
                AdditionalServiceCharge.DoesNotExist,
            ):
                messages.error(
                    request,
                    "Bill not found or access denied."
                )

            except ValueError as exc:
                messages.error(request, str(exc))

        return redirect(
            f"/hospital/billing/payment-collection/"
            f"?department={department}&source_id={source_id}"
        )

    return render(
        request,
        "billing/payment_collection.html",
        {
            "due_bills": due_bills,
            "selected_bill": selected_bill,
            "selected_department": selected_department,
            "selected_id": selected_id,
        },
    )



@login_required(login_url="login")
def outstanding_bills(request):
    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    # Approved discounts are already deducted from central bill totals.
    all_bills = _get_source_bills(customer)

    due_bills = [
        bill for bill in all_bills
        if _money(bill.get("due_amount")) > ZERO
    ]

    search = request.GET.get("q", "").strip()
    department = request.GET.get("department", "").strip().lower()

    if search:
        due_bills = [
            bill for bill in due_bills
            if _bill_search(bill, search)
        ]

    if department:
        due_bills = [
            bill for bill in due_bills
            if str(bill.get("source_module", "")).lower() == department
        ]

    total_due = sum(
        (_money(bill.get("due_amount")) for bill in due_bills),
        ZERO
    )

    total_billing = sum(
        (_money(bill.get("total_amount")) for bill in due_bills),
        ZERO
    )

    total_paid = sum(
        (_money(bill.get("paid_amount")) for bill in due_bills),
        ZERO
    )

    return render(request, "billing/outstanding_bills.html", {
        "due_bills": due_bills,
        "search": search,
        "selected_department": department,
        "total_due": total_due,
        "total_billing": total_billing,
        "total_paid": total_paid,
        "total_records": len(due_bills),
    })


@login_required(login_url="login")
def refund_management(request):
    from decimal import Decimal

    from django.db import transaction
    from django.db.models import Sum
    from django.contrib import messages

    from hospital.models import Bill, Payment
    from pathology.models import (
        PathologyReceipt,
        PathologyReceiptPayment,
    )
    from radiology.models import (
        RadiologyBooking,
        RadiologyPayment,
    )

    from .models import (
        PharmacySale,
        PharmacySalePayment,
        IPDCharge,
        BloodBankCharge,
        AdditionalServiceCharge,
        BillingSourcePayment,
        BillingRefund,
    )

    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    ZERO = Decimal("0.00")

    can_manage = (
        request.user.is_superuser
        or getattr(request.user, "role", "") == "customer"
    )

    # --------------------------------------------------
    # HELPER: MONEY
    # --------------------------------------------------
    def money(value):
        try:
            return Decimal(str(value or 0)).quantize(
                Decimal("0.01")
            )
        except Exception:
            return ZERO

    # --------------------------------------------------
    # HELPER: ACTUAL RECEIVED PAYMENT
    # --------------------------------------------------
    def get_received_amount(module, source):
        if module == "hospital":
            return money(
                Payment.objects.filter(
                    customer=customer,
                    bill=source,
                ).aggregate(
                    total=Sum("amount")
                )["total"]
            )

        elif module == "pathology":
            return money(
                PathologyReceiptPayment.objects.filter(
                    receipt=source,
                    receipt__customer=customer,
                ).aggregate(
                    total=Sum("amount")
                )["total"]
            )

        elif module == "radiology":
            return money(
                RadiologyPayment.objects.filter(
                    booking=source,
                    customer=customer,
                ).aggregate(
                    total=Sum("amount")
                )["total"]
            )

        elif module == "pharmacy":
            return money(
                PharmacySalePayment.objects.filter(
                    sale=source,
                    customer=customer,
                ).aggregate(
                    total=Sum("amount")
                )["total"]
            )

        elif module in {
            "ipd",
            "bloodbank",
            "emergency",
            "other",
        }:
            return money(
                BillingSourcePayment.objects.filter(
                    customer=customer,
                    source_module=module,
                    source_id=source.pk,
                ).aggregate(
                    total=Sum("amount")
                )["total"]
            )

        return ZERO

    # --------------------------------------------------
    # HELPER: FETCH SOURCE BILL WITH TENANT CHECK
    # --------------------------------------------------
    def get_refund_source(module, source_id, lock=False):
        query = None

        if module == "hospital":
            query = Bill.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module == "pathology":
            query = PathologyReceipt.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module == "radiology":
            query = RadiologyBooking.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module == "pharmacy":
            query = PharmacySale.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module == "ipd":
            query = IPDCharge.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module == "bloodbank":
            query = BloodBankCharge.objects.filter(
                customer=customer,
                pk=source_id,
            )

        elif module in {"emergency", "other"}:
            query = AdditionalServiceCharge.objects.filter(
                customer=customer,
                pk=source_id,
            )

            if module == "emergency":
                query = query.filter(
                    service_type__iexact="EMERGENCY"
                )
            else:
                query = query.filter(
                    service_type__iexact="OTHER"
                )

        else:
            raise ValueError("Select a valid department.")

        if lock:
            query = query.select_for_update()

        return query.select_related(
            "patient"
        ).get()

    # --------------------------------------------------
    # HELPER: GET PATIENT
    # --------------------------------------------------
    def get_source_patient(module, source):
        if module == "pathology":
            return getattr(
                source.patient,
                "hospital_patient",
                None,
            )

        if module == "ipd":
            return getattr(
                source.admission,
                "patient",
                None,
            )

        if module == "bloodbank":
            patient = getattr(source, "patient", None)

            if not patient:
                patient = getattr(
                    source.blood_issue,
                    "patient",
                    None,
                )

            return patient

        return getattr(source, "patient", None)

    # --------------------------------------------------
    # HELPER: REFUND ALREADY RESERVED
    # --------------------------------------------------
    def get_reserved_refunds(module, source_id, exclude_id=None):
        queryset = BillingRefund.objects.filter(
            customer=customer,
            source_module=module,
            source_bill_id=source_id,
        ).exclude(
            status="REJECTED"
        )

        if exclude_id:
            queryset = queryset.exclude(pk=exclude_id)

        return money(
            queryset.aggregate(
                total=Sum("amount")
            )["total"]
        )

    # --------------------------------------------------
    # SOURCE BILL LIST
    # --------------------------------------------------
    source_bills = [
        bill
        for bill in _get_source_bills(customer)
        if money(bill.get("paid_amount")) > ZERO
    ]

    # --------------------------------------------------
    # POST ACTIONS
    # --------------------------------------------------
    if request.method == "POST":

        action = request.POST.get(
            "action", ""
        ).strip()

        # ==============================================
        # ACTION 1: CREATE REFUND REQUEST
        # ==============================================
        if action == "create_refund":

            # Support both template formats:
            # source_bill = department:id
            # OR source_module + source_bill_id
            combined_source = request.POST.get(
                "source_bill", ""
            ).strip()

            department = request.POST.get(
                "source_module", ""
            ).strip().lower()

            source_id = request.POST.get(
                "source_bill_id", ""
            ).strip()

            if combined_source and not source_id:
                try:
                    department, source_id = (
                        combined_source.split(":", 1)
                    )
                    department = department.strip().lower()
                    source_id = source_id.strip()
                except ValueError:
                    messages.error(
                        request,
                        "Invalid source bill selection."
                    )
                    return redirect(
                        "billing:refund_management"
                    )

            method = request.POST.get(
                "refund_method", ""
            ).strip()

            reason = request.POST.get(
                "reason", ""
            ).strip()

            refund_amount = money(
                request.POST.get("amount")
            )

            valid_modules = {
                "hospital",
                "pathology",
                "radiology",
                "pharmacy",
                "ipd",
                "bloodbank",
                "emergency",
                "other",
            }

            try:
                if department not in valid_modules:
                    raise ValueError(
                        "Select a valid department."
                    )

                if not source_id or not source_id.isdigit():
                    raise ValueError(
                        "Select a valid source bill."
                    )

                if refund_amount <= ZERO:
                    raise ValueError(
                        "Enter a valid refund amount."
                    )

                valid_methods = {
                    choice[0]
                    for choice in BillingRefund.REFUND_METHODS
                }

                if method not in valid_methods:
                    raise ValueError(
                        "Select a valid refund method."
                    )

                if not reason:
                    raise ValueError(
                        "Please enter the refund reason."
                    )

                with transaction.atomic():

                    source = get_refund_source(
                        department,
                        source_id,
                        lock=True,
                    )

                    received_amount = get_received_amount(
                        department,
                        source,
                    )

                    reserved_amount = get_reserved_refunds(
                        department,
                        source.pk,
                    )

                    refundable_amount = (
                        received_amount - reserved_amount
                    )

                    if refundable_amount < ZERO:
                        refundable_amount = ZERO

                    if refund_amount > refundable_amount:
                        raise ValueError(
                            "Refund cannot exceed refundable balance "
                            f"₹{refundable_amount}."
                        )

                    patient = get_source_patient(
                        department,
                        source,
                    )

                    BillingRefund.objects.create(
                        customer=customer,
                        source_module=department,
                        source_bill_id=source.pk,
                        patient=patient,
                        refund_date=timezone.localdate(),
                        amount=refund_amount,
                        refund_method=method,
                        reason=reason,
                        status="PENDING",
                        created_by=request.user,
                    )

                messages.success(
                    request,
                    "Refund request created successfully and sent for approval."
                )

            except ValueError as exc:
                messages.error(request, str(exc))

            except (
                Bill.DoesNotExist,
                PathologyReceipt.DoesNotExist,
                RadiologyBooking.DoesNotExist,
                PharmacySale.DoesNotExist,
                IPDCharge.DoesNotExist,
                BloodBankCharge.DoesNotExist,
                AdditionalServiceCharge.DoesNotExist,
            ):
                messages.error(
                    request,
                    "Source bill not found or access denied."
                )

            except Exception as exc:
                messages.error(
                    request,
                    f"Unable to create refund request: {exc}"
                )

        # ==============================================
        # ACTION 2: UPDATE REFUND STATUS
        # ==============================================
        elif action == "update_status":

            if not can_manage:
                messages.error(
                    request,
                    "Only an authorized customer administrator can update refunds."
                )

            else:
                refund_id = request.POST.get(
                    "refund_id", ""
                ).strip()

                new_status = request.POST.get(
                    "new_status", ""
                ).strip().upper()

                transaction_id = request.POST.get(
                    "transaction_id", ""
                ).strip()

                try:
                    with transaction.atomic():

                        refund = BillingRefund.objects.select_for_update().get(
                            pk=refund_id,
                            customer=customer,
                        )

                        # ----------------------------------
                        # PENDING -> APPROVED / REJECTED
                        # ----------------------------------
                        if (
                            refund.status == "PENDING"
                            and new_status in {
                                "APPROVED",
                                "REJECTED",
                            }
                        ):
                            if new_status == "APPROVED":

                                source = get_refund_source(
                                    refund.source_module,
                                    refund.source_bill_id,
                                    lock=True,
                                )

                                received_amount = get_received_amount(
                                    refund.source_module,
                                    source,
                                )

                                reserved_amount = get_reserved_refunds(
                                    refund.source_module,
                                    refund.source_bill_id,
                                    exclude_id=refund.pk,
                                )

                                refundable_amount = (
                                    received_amount - reserved_amount
                                )

                                if refundable_amount < ZERO:
                                    refundable_amount = ZERO

                                if money(refund.amount) > refundable_amount:
                                    raise ValueError(
                                        "Approval failed. Available refundable "
                                        f"balance is ₹{refundable_amount}."
                                    )

                            refund.status = new_status
                            refund.approved_by = request.user

                            refund.save(
                                update_fields=[
                                    "status",
                                    "approved_by",
                                ]
                            )

                        # ----------------------------------
                        # APPROVED -> COMPLETED
                        # ----------------------------------
                        elif (
                            refund.status == "APPROVED"
                            and new_status == "COMPLETED"
                        ):

                            if not transaction_id:
                                raise ValueError(
                                    "Enter the refund transaction/reference number."
                                )

                            source = get_refund_source(
                                refund.source_module,
                                refund.source_bill_id,
                                lock=True,
                            )

                            received_amount = get_received_amount(
                                refund.source_module,
                                source,
                            )

                            reserved_amount = get_reserved_refunds(
                                refund.source_module,
                                refund.source_bill_id,
                                exclude_id=refund.pk,
                            )

                            refundable_amount = (
                                received_amount - reserved_amount
                            )

                            if refundable_amount < ZERO:
                                refundable_amount = ZERO

                            if money(refund.amount) > refundable_amount:
                                raise ValueError(
                                    "Refund completion failed. Available "
                                    f"refundable balance is ₹{refundable_amount}."
                                )

                            refund.status = "COMPLETED"
                            refund.transaction_id = transaction_id
                            refund.completed_at = timezone.now()
                            refund.save(
                                update_fields=[
                                    "status",
                                    "transaction_id",
                                    "completed_at",
                                ]
                            )

                        else:
                            raise ValueError(
                                "This refund status transition is not allowed."
                            )

                    messages.success(
                        request,
                        f"Refund status updated to {new_status} successfully."
                    )

                except BillingRefund.DoesNotExist:
                    messages.error(
                        request,
                        "Refund record not found."
                    )

                except (
                    Bill.DoesNotExist,
                    PathologyReceipt.DoesNotExist,
                    RadiologyBooking.DoesNotExist,
                    PharmacySale.DoesNotExist,
                    IPDCharge.DoesNotExist,
                    BloodBankCharge.DoesNotExist,
                    AdditionalServiceCharge.DoesNotExist,
                ):
                    messages.error(
                        request,
                        "Original source bill not found."
                    )

                except ValueError as exc:
                    messages.error(request, str(exc))

                except Exception as exc:
                    messages.error(
                        request,
                        f"Unable to update refund: {exc}"
                    )

        else:
            messages.error(
                request,
                "Invalid refund action."
            )

        return redirect("billing:refund_management")

    # --------------------------------------------------
    # REFUND LIST
    # --------------------------------------------------
    refunds = BillingRefund.objects.filter(
        customer=customer
    ).select_related(
        "patient",
        "created_by",
        "approved_by",
    ).order_by("-refund_date", "-id")

    selected_status = request.GET.get(
        "status", ""
    ).strip().upper()

    selected_department = request.GET.get(
        "department", ""
    ).strip().lower()

    valid_statuses = {
        "PENDING",
        "APPROVED",
        "COMPLETED",
        "REJECTED",
    }

    if selected_status in valid_statuses:
        refunds = refunds.filter(
            status=selected_status
        )
    else:
        selected_status = ""

    if selected_department in {
        "hospital",
        "pathology",
        "radiology",
        "pharmacy",
        "ipd",
        "bloodbank",
        "emergency",
        "other",
    }:
        refunds = refunds.filter(
            source_module=selected_department
        )
    else:
        selected_department = ""

    # --------------------------------------------------
    # REFUND TOTALS
    # --------------------------------------------------
    refund_totals = BillingRefund.objects.filter(
        customer=customer
    ).exclude(
        status="REJECTED"
    ).aggregate(
        total=Sum("amount")
    )

    refund_total = money(
        refund_totals.get("total")
    )

    completed_total = money(
        BillingRefund.objects.filter(
            customer=customer,
            status="COMPLETED",
        ).aggregate(
            total=Sum("amount")
        )["total"]
    )

    pending_total = money(
        BillingRefund.objects.filter(
            customer=customer,
            status="PENDING",
        ).aggregate(
            total=Sum("amount")
        )["total"]
    )

    approved_total = money(
        BillingRefund.objects.filter(
            customer=customer,
            status="APPROVED",
        ).aggregate(
            total=Sum("amount")
        )["total"]
    )

    return render(
        request,
        "billing/refund_management.html",
        {
            "source_bills": source_bills,
            "refunds": refunds,
            "refund_methods": BillingRefund.REFUND_METHODS,

            "selected_status": selected_status,
            "selected_department": selected_department,

            "total_refunds": refund_total,
            "completed_refunds": completed_total,
            "pending_refunds": pending_total,
            "approved_refunds": approved_total,

            "can_manage": can_manage,
        }
    )

def _as_report_date(value):
    """Convert a DateField/DateTimeField value into a local date."""
    if not value:
        return None

    if hasattr(value, "date"):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.date()

    return value





@login_required(login_url="login")
def daily_collection_report(request):
    from datetime import datetime
    from pathology.models import PathologyReceiptPayment
    from radiology.models import RadiologyPayment
    from .models import BillingSourcePayment

    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    selected_date = request.GET.get("date", "").strip()

    try:
        report_date = (
            datetime.strptime(selected_date, "%Y-%m-%d").date()
            if selected_date
            else timezone.localdate()
        )
    except ValueError:
        report_date = timezone.localdate()
        messages.error(
            request,
            "Invalid report date. Today's date is selected."
        )

    payment_records = []

    # --------------------------------
    # ORIGINAL DEPARTMENT PAYMENTS
    # --------------------------------
    sources = [
        (
            "Hospital",
            Payment.objects.filter(customer=customer),
        ),
        (
            "Pathology",
            PathologyReceiptPayment.objects.filter(
                receipt__customer=customer
            ),
        ),
        (
            "Radiology",
            RadiologyPayment.objects.filter(
                customer=customer
            ),
        ),
        (
            "Pharmacy",
            PharmacySalePayment.objects.filter(
                customer=customer
            ),
        ),
    ]

    for department_name, queryset in sources:
        for payment in queryset:

            payment_day = _as_report_date(
                getattr(payment, "payment_date", None)
            )

            if payment_day != report_date:
                continue

            payment_records.append({
                "department": department_name,
                "date": payment_day,
                "amount": _money(
                    getattr(payment, "amount", ZERO)
                ),
                "method": getattr(
                    payment,
                    "payment_method",
                    ""
                ),
                "reference": (
                    getattr(payment, "transaction_id", "")
                    or getattr(payment, "receipt_number", "")
                    or ""
                ),
            })

    # --------------------------------
    # IPD, BLOOD BANK, EMERGENCY, OTHER
    # --------------------------------
    additional_payments = BillingSourcePayment.objects.filter(
        customer=customer,
        payment_date__date=report_date,
        source_module__in=[
            "ipd",
            "bloodbank",
            "emergency",
            "other",
        ],
    )

    department_names = {
        "ipd": "IPD",
        "bloodbank": "Blood Bank",
        "emergency": "Emergency",
        "other": "Other Services",
    }

    for payment in additional_payments:

        payment_records.append({
            "department": department_names.get(
                payment.source_module,
                "Other",
            ),
            "date": _as_report_date(payment.payment_date),
            "amount": _money(payment.amount),
            "method": payment.payment_method,
            "reference": (
                payment.transaction_id
                or f"{payment.source_module.upper()}-{payment.source_id}"
            ),
        })

    payment_records.sort(
        key=lambda item: (
            item["department"],
            str(item["reference"])
        )
    )

    # --------------------------------
    # PAYMENT METHOD NORMALIZATION
    # --------------------------------
    def normalize_payment_method(raw_method):
        raw_method = str(
            raw_method or ""
        ).strip().lower()

        if raw_method == "cash":
            return "Cash"

        elif raw_method == "upi":
            return "UPI"

        elif raw_method == "card":
            return "Card"

        elif raw_method in ("bank", "bank transfer"):
            return "Bank Transfer"

        elif raw_method == "cheque":
            return "Cheque"

        return "Other"

    # --------------------------------
    # COLLECTION TOTALS
    # --------------------------------
    department_totals = {}

    method_names = [
        "Cash",
        "UPI",
        "Card",
        "Bank Transfer",
        "Cheque",
        "Other",
    ]

    method_totals = {
        method: ZERO
        for method in method_names
    }

    department_method_grand_totals = {}
    department_method_totals = {}

    for item in payment_records:

        department = item["department"]
        amount = item["amount"]

        method_name = normalize_payment_method(
            item["method"]
        )

        # Department total
        department_totals[department] = (
            department_totals.get(department, ZERO)
            + amount
        )

        department_method_grand_totals[department] = (
            department_method_grand_totals.get(
                department,
                ZERO
            ) + amount
        )

        # Overall method total
        method_totals[method_name] += amount

        # Department + method total
        if department not in department_method_totals:
            department_method_totals[department] = {
                method: ZERO
                for method in method_names
            }

        department_method_totals[department][method_name] += amount

    total_collection = sum(
        (
            item["amount"]
            for item in payment_records
        ),
        ZERO,
    )

    return render(
        request,
        "billing/daily_collection_report.html",
        {
            "report_date": report_date,
            "payment_records": payment_records,
            "department_totals": department_totals,
            "method_totals": method_totals,
            "department_method_grand_totals": (
                department_method_grand_totals
            ),
            "department_method_totals": (
                department_method_totals
            ),
            "total_collection": total_collection,
            "total_transactions": len(payment_records),
        }
    )



@login_required(login_url="login")
def department_billing_report(request):
    from datetime import datetime
    from decimal import Decimal

    from pathology.models import PathologyReceiptPayment
    from radiology.models import RadiologyPayment

    from .models import (
        PharmacySalePayment,
        BillingSourcePayment,
        BillingRefund,
        BillingDiscount,
        HospitalExpense,
    )

    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    ZERO = Decimal("0.00")

    # --------------------------------------------------
    # HELPERS
    # --------------------------------------------------
    def amount(value):
        try:
            return Decimal(str(value or 0)).quantize(
                Decimal("0.01")
            )
        except Exception:
            return ZERO

    def report_date(value):
        if not value:
            return None

        return _as_report_date(value)

    def in_date_range(value, start, end):
        value = report_date(value)

        if not value:
            return False

        if start and value < start:
            return False

        if end and value > end:
            return False

        return True

    # --------------------------------------------------
    # DATE FILTERS
    # --------------------------------------------------
    start_value = request.GET.get(
        "start_date", ""
    ).strip()

    end_value = request.GET.get(
        "end_date", ""
    ).strip()

    selected_department = request.GET.get(
        "department", ""
    ).strip().lower()

    start_date = None
    end_date = None

    try:
        if start_value:
            start_date = datetime.strptime(
                start_value, "%Y-%m-%d"
            ).date()
    except ValueError:
        messages.error(request, "Invalid start date.")
        start_value = ""

    try:
        if end_value:
            end_date = datetime.strptime(
                end_value, "%Y-%m-%d"
            ).date()
    except ValueError:
        messages.error(request, "Invalid end date.")
        end_value = ""

    if start_date and end_date and start_date > end_date:
        messages.error(
            request,
            "Start date cannot be after end date."
        )
        start_date = None
        end_date = None
        start_value = ""
        end_value = ""

    # --------------------------------------------------
    # DEPARTMENT MASTER
    # --------------------------------------------------
    department_names = {
        "hospital": "Hospital",
        "pathology": "Pathology",
        "radiology": "Radiology",
        "pharmacy": "Pharmacy",
        "ipd": "IPD",
        "bloodbank": "Blood Bank",
        "emergency": "Emergency",
        "other": "Other Services",
    }

    valid_departments = set(department_names.keys())

    if selected_department not in valid_departments:
        selected_department = ""

    def department_label(module):
        module = str(module or "").lower()
        return department_names.get(
            module,
            module.replace("_", " ").title() or "Other"
        )

    def department_allowed(module):
        return (
            not selected_department
            or str(module or "").lower() == selected_department
        )

    # --------------------------------------------------
    # INITIALIZE DEPARTMENT SUMMARY
    # --------------------------------------------------
    department_summary = {}

    def get_department_summary(module):
        label = department_label(module)

        if label not in department_summary:
            department_summary[label] = {
                "bill_count": 0,
                "total_amount": ZERO,
                "paid_amount": ZERO,
                "due_amount": ZERO,
                "collection_amount": ZERO,
                "refund_amount": ZERO,
                "discount_amount": ZERO,
                "expense_amount": ZERO,
            }

        return department_summary[label]

    # --------------------------------------------------
    # 1. ALL SOURCE BILLS
    # --------------------------------------------------
    bills = _get_source_bills(customer)

    filtered_bills = []

    for bill in bills:
        module = str(
            bill.get("source_module") or ""
        ).lower()

        if not department_allowed(module):
            continue

        bill_date = report_date(
            bill.get("bill_date")
        )

        if start_date and (
            not bill_date or bill_date < start_date
        ):
            continue

        if end_date and (
            not bill_date or bill_date > end_date
        ):
            continue

        filtered_bills.append(bill)

        summary = get_department_summary(module)

        summary["bill_count"] += 1
        summary["total_amount"] += amount(
            bill.get("total_amount")
        )
        summary["paid_amount"] += amount(
            bill.get("paid_amount")
        )
        summary["due_amount"] += amount(
            bill.get("due_amount")
        )

    # --------------------------------------------------
    # 2. PAYMENT METHOD SUMMARY
    # --------------------------------------------------
    method_keys = [
        "Cash",
        "UPI",
        "Card",
        "Bank_Transfer",
        "Cheque",
        "Other",
    ]

    method_totals = {
        key: ZERO for key in method_keys
    }

    department_payment_summary = {}

    def normalize_payment_method(raw_method):
        method = str(
            raw_method or ""
        ).strip().lower().replace("_", " ")

        if method == "cash":
            return "Cash"

        if method == "upi":
            return "UPI"

        if method == "card":
            return "Card"

        if method in ("bank", "bank transfer"):
            return "Bank_Transfer"

        if method == "cheque":
            return "Cheque"

        return "Other"

    def add_payment(module, payment):
        module = str(module or "").lower()

        if not department_allowed(module):
            return

        payment_date = report_date(
            getattr(payment, "payment_date", None)
        )

        if not in_date_range(
            payment_date, start_date, end_date
        ):
            return

        label = department_label(module)
        method_key = normalize_payment_method(
            getattr(payment, "payment_method", "")
        )

        paid_amount = amount(
            getattr(payment, "amount", ZERO)
        )

        if label not in department_payment_summary:
            department_payment_summary[label] = {
                key: ZERO for key in method_keys
            }
            department_payment_summary[label].update({
                "total": ZERO,
                "transactions": 0,
            })

        summary = department_payment_summary[label]

        summary[method_key] += paid_amount
        summary["total"] += paid_amount
        summary["transactions"] += 1

        method_totals[method_key] += paid_amount

        get_department_summary(module)[
            "collection_amount"
        ] += paid_amount

    # --------------------------------------------------
    # 3. ORIGINAL DEPARTMENT PAYMENTS
    # --------------------------------------------------
    from hospital.models import Payment

    payment_sources = [
        (
            "hospital",
            Payment.objects.filter(customer=customer),
        ),
        (
            "pathology",
            PathologyReceiptPayment.objects.filter(
                receipt__customer=customer
            ),
        ),
        (
            "radiology",
            RadiologyPayment.objects.filter(
                customer=customer
            ),
        ),
        (
            "pharmacy",
            PharmacySalePayment.objects.filter(
                customer=customer
            ),
        ),
    ]

    for module, queryset in payment_sources:
        for payment in queryset:
            add_payment(module, payment)

    # --------------------------------------------------
    # 4. IPD / BLOOD BANK / EMERGENCY / OTHER PAYMENTS
    # --------------------------------------------------
    additional_payments = BillingSourcePayment.objects.filter(
        customer=customer,
        source_module__in=[
            "ipd",
            "bloodbank",
            "emergency",
            "other",
        ],
    )

    for payment in additional_payments:
        add_payment(
            payment.source_module,
            payment
        )

    # --------------------------------------------------
    # 5. REFUND SUMMARY
    # Only COMPLETED refunds are counted
    # --------------------------------------------------
    refund_total = ZERO
    refund_count = 0
    refund_department_summary = {}

    refunds = BillingRefund.objects.filter(
        customer=customer,
        status="COMPLETED",
    ).select_related("patient")

    for refund in refunds:
        module = str(
            refund.source_module or ""
        ).lower()

        if not department_allowed(module):
            continue

        if not in_date_range(
            refund.refund_date, start_date, end_date
        ):
            continue

        refund_amount = amount(refund.amount)
        label = department_label(module)

        refund_total += refund_amount
        refund_count += 1

        refund_department_summary[label] = (
            refund_department_summary.get(label, ZERO)
            + refund_amount
        )

        get_department_summary(module)[
            "refund_amount"
        ] += refund_amount

    # --------------------------------------------------
    # 6. APPROVED DISCOUNT SUMMARY
    # --------------------------------------------------
    discount_total = ZERO
    discount_count = 0
    discount_department_summary = {}

    discounts = BillingDiscount.objects.filter(
        customer=customer,
        status="APPROVED",
    ).select_related("patient")

    for discount in discounts:
        module = str(
            discount.source_module or ""
        ).lower()

        if not department_allowed(module):
            continue

        discount_date = (
            getattr(discount, "approved_at", None)
            or getattr(discount, "created_at", None)
        )

        if not in_date_range(
            discount_date, start_date, end_date
        ):
            continue

        discount_amount = amount(
            discount.discount_amount
        )

        label = department_label(module)

        discount_total += discount_amount
        discount_count += 1

        discount_department_summary[label] = (
            discount_department_summary.get(label, ZERO)
            + discount_amount
        )

        get_department_summary(module)[
            "discount_amount"
        ] += discount_amount

    # --------------------------------------------------
    # 7. EXPENSE SUMMARY
    # --------------------------------------------------
    expense_total = ZERO
    expense_count = 0
    expense_records = []

    expenses = HospitalExpense.objects.filter(
        customer=customer
    )

    for expense in expenses:
        expense_date = (
            getattr(expense, "expense_date", None)
            or getattr(expense, "date", None)
            or getattr(expense, "created_at", None)
        )

        if not in_date_range(
            expense_date, start_date, end_date
        ):
            continue

        expense_amount = amount(
            getattr(expense, "amount", ZERO)
        )

        expense_total += expense_amount
        expense_count += 1

        expense_records.append({
            "date": report_date(expense_date),
            "reference": (
                getattr(expense, "reference", "")
                or getattr(expense, "voucher_number", "")
                or f"EXP-{expense.pk}"
            ),
            "category": (
                getattr(expense, "category", "")
                or getattr(expense, "expense_type", "")
                or "General"
            ),
            "description": (
                getattr(expense, "description", "")
                or getattr(expense, "title", "")
                or "Hospital Expense"
            ),
            "amount": expense_amount,
        })

    # --------------------------------------------------
    # 8. GRAND BILLING TOTALS
    # --------------------------------------------------
    total_billing = sum(
        (
            item["total_amount"]
            for item in department_summary.values()
        ),
        ZERO,
    )

    total_paid = sum(
        (
            item["paid_amount"]
            for item in department_summary.values()
        ),
        ZERO,
    )

    total_due = sum(
        (
            item["due_amount"]
            for item in department_summary.values()
        ),
        ZERO,
    )

    total_collection = sum(
        (
            item["total"]
            for item in department_payment_summary.values()
        ),
        ZERO,
    )

    total_bills = sum(
        (
            item["bill_count"]
            for item in department_summary.values()
        ),
        0,
    )

    total_transactions = sum(
        (
            item["transactions"]
            for item in department_payment_summary.values()
        ),
        0,
    )

    # --------------------------------------------------
    # 9. NET COLLECTION
    # --------------------------------------------------
    net_collection = (
        total_collection - refund_total
    )

    # --------------------------------------------------
    # 10. FINAL CONTEXT
    # --------------------------------------------------
    context = {
        # Existing template data
        "bills": filtered_bills,
        "department_summary": department_summary,
        "department_payment_summary": department_payment_summary,
        "method_totals": method_totals,

        "start_date": start_value,
        "end_date": end_value,
        "selected_department": selected_department,

        "total_billing": total_billing,
        "total_paid": total_paid,
        "total_due": total_due,
        "total_collection": total_collection,

        "total_bills": total_bills,
        "total_transactions": total_transactions,

        # New refund summary
        "refund_total": refund_total,
        "refund_count": refund_count,
        "refund_department_summary": refund_department_summary,

        # New discount summary
        "discount_total": discount_total,
        "discount_count": discount_count,
        "discount_department_summary": discount_department_summary,

        # New expense summary
        "expense_total": expense_total,
        "expense_count": expense_count,
        "expense_records": expense_records,

        # Net collection after completed refunds
        "net_collection": net_collection,
    }

    return render(
        request,
        "billing/department_billing_report.html",
        context,
    )

@login_required(login_url="login")
def discount_management(request):
    from decimal import Decimal, ROUND_HALF_UP

    from django.contrib import messages
    from django.db import transaction
    from django.db.models import Sum

    from billing.models import (
        BillingDiscount,
        BillingSourcePayment,
        PharmacySale,
        IPDCharge,
        BloodBankCharge,
        AdditionalServiceCharge,
    )

    from hospital.models import Bill
    from pathology.models import PathologyReceipt
    from radiology.models import RadiologyBooking

    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    can_manage = (
        request.user.is_superuser
        or getattr(request.user, "role", "") == "customer"
    )

    CENT = Decimal("0.01")

    def money(value):
        return Decimal(str(value or ZERO)).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

    def get_source(department, source_id):
        """
        Return a tenant-scoped source record and its patient.
        """

        if department == "hospital":
            source = Bill.objects.select_for_update().get(
                pk=source_id,
                customer=customer,
            )
            return source, source.patient

        if department == "pathology":
            source = PathologyReceipt.objects.select_for_update().get(
                pk=source_id,
                customer=customer,
            )
            patient = getattr(
                source.patient,
                "hospital_patient",
                None,
            )
            return source, patient

        if department == "radiology":
            source = RadiologyBooking.objects.select_for_update().get(
                pk=source_id,
                customer=customer,
            )
            return source, source.patient

        if department == "pharmacy":
            source = PharmacySale.objects.select_for_update().get(
                pk=source_id,
                customer=customer,
            )
            return source, source.patient

        if department == "ipd":
            source = IPDCharge.objects.select_for_update().select_related(
                "admission__patient"
            ).get(
                pk=source_id,
                customer=customer,
                is_billed=False,
                hospital_bill__isnull=True,
            )
            return source, source.admission.patient

        if department == "bloodbank":
            source = BloodBankCharge.objects.select_for_update().select_related(
                "patient",
                "blood_issue",
            ).get(
                pk=source_id,
                customer=customer,
                is_billed=False,
                hospital_bill__isnull=True,
            )

            patient = source.patient

            if not patient and source.blood_issue:
                patient = getattr(
                    source.blood_issue,
                    "patient",
                    None,
                )

            return source, patient

        if department in ("emergency", "other"):
            service_type = (
                "EMERGENCY"
                if department == "emergency"
                else "OTHER"
            )

            source = AdditionalServiceCharge.objects.select_for_update().get(
                pk=source_id,
                customer=customer,
                service_type=service_type,
            )
            return source, source.patient

        raise ValueError("Invalid billing department.")

    def get_current_bill(department, source_id):
        """
        Get the current effective bill from the central billing service.
        """
        current_bills = _get_source_bills(customer)

        return next(
            (
                item for item in current_bills
                if item.get("source_module") == department
                and str(item.get("source_id")) == str(source_id)
            ),
            None,
        )

    def get_pending_reserved(department, source_id, exclude_id=None):
        queryset = BillingDiscount.objects.filter(
            customer=customer,
            source_module=department,
            source_bill_id=source_id,
            status="PENDING",
        )

        if exclude_id:
            queryset = queryset.exclude(pk=exclude_id)

        return money(
            queryset.aggregate(
                total=Sum("discount_amount")
            )["total"]
        )

    # -------------------------------------------------
    # CREATE DISCOUNT / APPROVE / REJECT
    # -------------------------------------------------

    if request.method == "POST":

        action = request.POST.get("action", "").strip()

        # =============================================
        # CREATE DISCOUNT REQUEST
        # =============================================

        if action == "create_discount":

            department = request.POST.get(
                "source_module", ""
            ).strip().lower()

            source_id = request.POST.get(
                "source_bill_id", ""
            ).strip()

            discount_type = request.POST.get(
                "discount_type", ""
            ).strip().upper()

            reason = request.POST.get(
                "reason", ""
            ).strip()

            try:
                source_id = int(source_id)

                discount_value = money(
                    request.POST.get("discount_value")
                )

                if department not in DEPARTMENTS:
                    raise ValueError("Invalid department selected.")

                if discount_type not in ("FIXED", "PERCENT"):
                    raise ValueError("Select a valid discount type.")

                if discount_value <= ZERO:
                    raise ValueError("Discount value must be greater than zero.")

                if discount_type == "PERCENT" and discount_value > Decimal("100"):
                    raise ValueError("Percentage discount cannot exceed 100%.")

                if not reason:
                    raise ValueError("Please enter the discount reason.")

                with transaction.atomic():

                    source, patient = get_source(
                        department,
                        source_id,
                    )

                    bill_data = get_current_bill(
                        department,
                        source.pk,
                    )

                    if not bill_data:
                        raise ValueError("Selected bill was not found.")

                    current_due = money(
                        bill_data.get("due_amount")
                    )

                    pending_reserved = get_pending_reserved(
                        department,
                        source.pk,
                    )

                    available_due = max(
                        ZERO,
                        current_due - pending_reserved,
                    )

                    if available_due <= ZERO:
                        raise ValueError(
                            "There is no remaining balance eligible for discount."
                        )

                    if discount_type == "PERCENT":
                        discount_amount = money(
                            available_due
                            * discount_value
                            / Decimal("100")
                        )
                    else:
                        discount_amount = discount_value

                    if discount_amount <= ZERO:
                        raise ValueError(
                            "Calculated discount must be greater than zero."
                        )

                    if discount_amount > available_due:
                        raise ValueError(
                            f"Discount cannot exceed available due ₹{available_due:.2f}."
                        )

                    discount = BillingDiscount.objects.create(
                        customer=customer,
                        source_module=department,
                        source_bill_id=source.pk,
                        patient=patient,
                        discount_type=discount_type,
                        discount_value=discount_value,
                        discount_amount=discount_amount,
                        reason=reason,
                        status="PENDING",
                        created_by=request.user,
                    )

                    if not discount.discount_number:
                        discount.discount_number = (
                            f"DISC-{customer.pk}-{discount.pk:06d}"
                        )
                        discount.save(
                            update_fields=["discount_number"]
                        )

                messages.success(
                    request,
                    "Discount request created successfully. It is waiting for approval.",
                )

            except (
                ValueError,
                TypeError,
            ) as exc:
                messages.error(request, str(exc))

            except (
                Bill.DoesNotExist,
                PathologyReceipt.DoesNotExist,
                RadiologyBooking.DoesNotExist,
                PharmacySale.DoesNotExist,
                IPDCharge.DoesNotExist,
                BloodBankCharge.DoesNotExist,
                AdditionalServiceCharge.DoesNotExist,
            ):
                messages.error(
                    request,
                    "Source bill not found or you do not have access to it.",
                )

        # =============================================
        # APPROVE / REJECT DISCOUNT
        # =============================================

        elif action == "update_status":

            if not can_manage:
                messages.error(
                    request,
                    "Only an authorized customer administrator can approve or reject discounts.",
                )

            else:
                discount_id = request.POST.get(
                    "discount_id", ""
                ).strip()

                new_status = request.POST.get(
                    "new_status", ""
                ).strip().upper()

                try:
                    with transaction.atomic():

                        discount = BillingDiscount.objects.select_for_update().get(
                            pk=discount_id,
                            customer=customer,
                        )

                        if discount.status != "PENDING":
                            raise ValueError(
                                "Only pending discount requests can be updated."
                            )

                        if new_status not in ("APPROVED", "REJECTED"):
                            raise ValueError("Invalid discount status.")

                        if new_status == "APPROVED":

                            # Lock the source and re-check its current due.
                            source, patient = get_source(
                                discount.source_module,
                                discount.source_bill_id,
                            )

                            bill_data = get_current_bill(
                                discount.source_module,
                                discount.source_bill_id,
                            )

                            if not bill_data:
                                raise ValueError(
                                    "The original bill is no longer available."
                                )

                            current_due = money(
                                bill_data.get("due_amount")
                            )

                            other_pending = get_pending_reserved(
                                discount.source_module,
                                discount.source_bill_id,
                                exclude_id=discount.pk,
                            )

                            available_due = max(
                                ZERO,
                                current_due - other_pending,
                            )

                            if money(discount.discount_amount) > available_due:
                                raise ValueError(
                                    "This discount can no longer be approved because "
                                    f"the remaining eligible due is ₹{available_due:.2f}."
                                )

                            discount.patient = patient

                            discount.status = new_status

                            update_fields = [
                                       "status",
                                    ]

                        if new_status == "APPROVED":
                            discount.approved_by = request.user
                            discount.approved_at = timezone.now()

                            update_fields.extend([
                                 "approved_by",
                                 "approved_at",
                                         ])

                        if new_status == "APPROVED":
                            discount.patient = patient
                            update_fields.append("patient")

                            discount.save(update_fields=update_fields)

                    if new_status == "APPROVED":
                        messages.success(
                            request,
                            "Discount approved. Central Billing totals and due amounts have been adjusted.",
                        )
                    else:
                        messages.success(
                            request,
                            "Discount request rejected successfully.",
                        )

                except BillingDiscount.DoesNotExist:
                    messages.error(request, "Discount request not found.")

                except (
                    Bill.DoesNotExist,
                    PathologyReceipt.DoesNotExist,
                    RadiologyBooking.DoesNotExist,
                    PharmacySale.DoesNotExist,
                    IPDCharge.DoesNotExist,
                    BloodBankCharge.DoesNotExist,
                    AdditionalServiceCharge.DoesNotExist,
                ):
                    messages.error(
                        request,
                        "Original bill not found or access denied.",
                    )

                except ValueError as exc:
                    messages.error(request, str(exc))

        return redirect("billing:discount_management")

    # -------------------------------------------------
    # DISCOUNT LIST
    # -------------------------------------------------

    discounts = BillingDiscount.objects.filter(
        customer=customer,
    ).select_related(
        "patient",
        "created_by",
        "approved_by",
    )

    selected_status = request.GET.get(
        "status", ""
    ).strip().upper()

    selected_department = request.GET.get(
        "department", ""
    ).strip().lower()

    valid_statuses = {
        choice[0]
        for choice in BillingDiscount.DISCOUNT_STATUS
    }

    if selected_status in valid_statuses:
        discounts = discounts.filter(
            status=selected_status
        )
    else:
        selected_status = ""

    if selected_department in DEPARTMENTS:
        discounts = discounts.filter(
            source_module=selected_department
        )
    else:
        selected_department = ""

    all_discounts = BillingDiscount.objects.filter(
        customer=customer,
    )

    pending_total = money(
        all_discounts.filter(
            status="PENDING"
        ).aggregate(
            total=Sum("discount_amount")
        )["total"]
    )

    approved_total = money(
        all_discounts.filter(
            status="APPROVED"
        ).aggregate(
            total=Sum("discount_amount")
        )["total"]
    )

    rejected_total = money(
        all_discounts.filter(
            status="REJECTED"
        ).aggregate(
            total=Sum("discount_amount")
        )["total"]
    )

    source_bills = [
        bill for bill in _get_source_bills(customer)
        if money(bill.get("due_amount")) > ZERO
    ]

    return render(
        request,
        "billing/discount_management.html",
        {
            "source_bills": source_bills,
            "discounts": discounts,
            "discount_types": BillingDiscount.DISCOUNT_TYPES,
            "selected_status": selected_status,
            "selected_department": selected_department,
            "total_discount_requests": discounts.count(),
            "reserved_discount_total": pending_total + approved_total,
            "pending_discount_total": pending_total,
            "approved_discount_total": approved_total,
            "rejected_discount_total": rejected_total,
            "can_manage": can_manage,
        },
    )

@login_required
def expense_management(request):
    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    expenses = HospitalExpense.objects.filter(
        customer=customer
    ).select_related("created_by")

    # Filters
    search = request.GET.get("search", "").strip()
    category = request.GET.get("category", "").strip()
    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()

    if search:
        expenses = expenses.filter(
            Q(expense_number__icontains=search) |
            Q(description__icontains=search) |
            Q(paid_to__icontains=search) |
            Q(reference_number__icontains=search)
        )

    if category:
        expenses = expenses.filter(category=category)

    if start_date:
        expenses = expenses.filter(expense_date__gte=start_date)

    if end_date:
        expenses = expenses.filter(expense_date__lte=end_date)

    # Summary
    all_expenses = HospitalExpense.objects.filter(
        customer=customer
    )

    today = timezone.localdate()

    total_expense = all_expenses.aggregate(
        total=Sum("amount")
    )["total"] or 0

    today_expense = all_expenses.filter(
        expense_date=today
    ).aggregate(
        total=Sum("amount")
    )["total"] or 0

    filtered_total = expenses.aggregate(
        total=Sum("amount")
    )["total"] or 0

    return render(
        request,
        "billing/expense_management.html",
        {
            "expenses": expenses,
            "search": search,
            "selected_category": category,
            "start_date": start_date,
            "end_date": end_date,
            "categories": HospitalExpense.EXPENSE_CATEGORIES,
            "total_expense": total_expense,
            "today_expense": today_expense,
            "filtered_total": filtered_total,
        }
    )


@login_required
def expense_create(request):
    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    if request.method == "POST":
        form = HospitalExpenseForm(request.POST)

        if form.is_valid():
            expense = form.save(commit=False)
            expense.customer = customer
            expense.created_by = request.user
            expense.save()

            messages.success(
                request,
                f"Expense {expense.expense_number} created successfully."
            )

            return redirect("billing:expense_management")

    else:
        form = HospitalExpenseForm()

    return render(
        request,
        "billing/expense_form.html",
        {
            "form": form,
            "page_title": "Add New Expense",
            "button_text": "Save Expense",
        }
    )


@login_required
def expense_edit(request, expense_id):
    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    expense = get_object_or_404(
        HospitalExpense,
        pk=expense_id,
        customer=customer
    )

    if request.method == "POST":
        form = HospitalExpenseForm(
            request.POST,
            instance=expense
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                f"Expense {expense.expense_number} updated successfully."
            )

            return redirect("billing:expense_management")

    else:
        form = HospitalExpenseForm(instance=expense)

    return render(
        request,
        "billing/expense_form.html",
        {
            "form": form,
            "expense": expense,
            "page_title": "Edit Expense",
            "button_text": "Update Expense",
        }
    )


@login_required
def expense_delete(request, expense_id):
    customer = get_billing_customer(request)

    if not customer:
        return redirect("/hospital/")

    expense = get_object_or_404(
        HospitalExpense,
        pk=expense_id,
        customer=customer
    )

    if request.method == "POST":
        expense_number = expense.expense_number
        expense.delete()

        messages.success(
            request,
            f"Expense {expense_number} deleted successfully."
        )

    return redirect("billing:expense_management")



@login_required(login_url="login")
def accounts_ledger(request):
    from datetime import date, datetime
    from decimal import Decimal

    from django.contrib import messages
    from django.db.models import Q
    from django.utils import timezone

    from hospital.models import Bill, Payment
    from pathology.models import PathologyReceipt, PathologyReceiptPayment
    from radiology.models import RadiologyBooking, RadiologyPayment

    from billing.models import (
        PharmacySale,
        PharmacySalePayment,
        IPDCharge,
        BloodBankCharge,
        AdditionalServiceCharge,
        BillingSourcePayment,
        BillingRefund,
        BillingDiscount,
        HospitalExpense,
    )

    ZERO = Decimal("0.00")

    customer = get_billing_customer(request)
    if not customer:
        return redirect("/hospital/")

    # --------------------------------------------------
    # FILTERS
    # --------------------------------------------------
    start_value = request.GET.get("start_date", "").strip()
    end_value = request.GET.get("end_date", "").strip()
    department = request.GET.get("department", "").strip().lower()
    search = request.GET.get("search", "").strip()

    start_date = None
    end_date = None

    try:
        if start_value:
            start_date = datetime.strptime(
                start_value, "%Y-%m-%d"
            ).date()

        if end_value:
            end_date = datetime.strptime(
                end_value, "%Y-%m-%d"
            ).date()

        if start_date and end_date and start_date > end_date:
            messages.error(
                request,
                "Start Date cannot be after End Date."
            )
            start_date = None
            end_date = None

    except ValueError:
        messages.error(request, "Invalid date filter.")
        start_date = None
        end_date = None

    entries = []

    # --------------------------------------------------
    # HELPER FUNCTIONS
    # --------------------------------------------------
    def money(value):
        try:
            return Decimal(str(value or 0)).quantize(
                Decimal("0.01")
            )
        except Exception:
            return ZERO

    def get_patient_name(patient):
        if not patient:
            return "—"

        return (
            getattr(patient, "name", "")
            or getattr(patient, "patient_name", "")
            or getattr(patient, "full_name", "")
            or "—"
        )

    def get_entry_date(value):
        if not value:
            return None

        if isinstance(value, datetime):
            if timezone.is_aware(value):
                return timezone.localtime(value).date()
            return value.date()

        if isinstance(value, date):
            return value

        return None

    def add_entry(
        date_value,
        module,
        patient,
        reference,
        description,
        debit=ZERO,
        credit=ZERO,
    ):
        entry_date = get_entry_date(date_value)

        if not entry_date:
            return

        debit_amount = money(debit)
        credit_amount = money(credit)

        if debit_amount == ZERO and credit_amount == ZERO:
            return

        entries.append({
            "date": entry_date,
            "department": module,
            "patient": patient or "—",
            "reference": reference or "—",
            "description": description or "—",
            "debit": debit_amount,
            "credit": credit_amount,
        })

    def payment_description(method):
        return f"Payment - {str(method or 'Other').replace('_', ' ').title()}"

    # ==================================================
    # 1. HOSPITAL BILLS
    # ==================================================
    for bill in Bill.objects.filter(
        customer=customer
    ).select_related("patient"):

        add_entry(
            bill.bill_date,
            "Hospital",
            get_patient_name(bill.patient),
            bill.bill_number,
            "Hospital Bill",
            debit=bill.total_amount,
        )

    # ==================================================
    # 2. HOSPITAL PAYMENTS
    # ==================================================
    for payment in Payment.objects.filter(
        customer=customer
    ).select_related("bill__patient"):

        bill = payment.bill

        add_entry(
            payment.payment_date,
            "Hospital",
            get_patient_name(bill.patient if bill else None),
            payment.transaction_id or (
                bill.bill_number if bill else "Hospital Payment"
            ),
            payment_description(payment.payment_method),
            credit=payment.amount,
        )

    # ==================================================
    # 3. PATHOLOGY RECEIPTS
    # ==================================================
    for receipt in PathologyReceipt.objects.filter(
        customer=customer
    ).select_related("patient"):

        receipt_total = (
            money(receipt.total_amount)
            - money(receipt.discount)
        )

        add_entry(
            receipt.receipt_date,
            "Pathology",
            get_patient_name(receipt.patient),
            receipt.receipt_no,
            "Pathology Receipt",
            debit=max(receipt_total, ZERO),
        )

    # ==================================================
    # 4. PATHOLOGY PAYMENTS
    # ==================================================
    for payment in PathologyReceiptPayment.objects.filter(
        receipt__customer=customer
    ).select_related("receipt__patient"):

        receipt = payment.receipt

        add_entry(
            payment.payment_date,
            "Pathology",
            get_patient_name(receipt.patient),
            payment.transaction_id or receipt.receipt_no,
            payment_description(payment.payment_method),
            credit=payment.amount,
        )

    # ==================================================
    # 5. RADIOLOGY BOOKINGS
    # ==================================================
    for booking in RadiologyBooking.objects.filter(
        customer=customer
    ).exclude(
        status__iexact="cancelled"
    ).select_related("patient"):

        add_entry(
            booking.booking_date,
            "Radiology",
            get_patient_name(booking.patient),
            booking.receipt_number or f"RAD-{booking.pk}",
            "Radiology Booking",
            debit=booking.net_amount,
        )

    # ==================================================
    # 6. RADIOLOGY PAYMENTS
    # ==================================================
    for payment in RadiologyPayment.objects.filter(
        customer=customer
    ).select_related("booking__patient"):

        booking = payment.booking

        add_entry(
            payment.payment_date,
            "Radiology",
            get_patient_name(booking.patient if booking else None),
            payment.transaction_id or payment.receipt_number,
            payment_description(payment.payment_method),
            credit=payment.amount,
        )

    # ==================================================
    # 7. PHARMACY SALES
    # ==================================================
    for sale in PharmacySale.objects.filter(
        customer=customer
    ).select_related("patient"):

        add_entry(
            sale.sale_date,
            "Pharmacy",
            get_patient_name(sale.patient),
            sale.invoice_number,
            "Pharmacy Sale",
            debit=sale.total_amount,
        )

    # ==================================================
    # 8. PHARMACY PAYMENTS
    # ==================================================
    for payment in PharmacySalePayment.objects.filter(
        customer=customer
    ).select_related("sale__patient"):

        sale = payment.sale

        add_entry(
            payment.payment_date,
            "Pharmacy",
            get_patient_name(sale.patient if sale else None),
            payment.transaction_id or sale.invoice_number,
            payment_description(payment.payment_method),
            credit=payment.amount,
        )

    # ==================================================
    # 9. IPD CHARGES
    # Hospital Bill mein already included charges exclude
    # ==================================================
    ipd_charges = IPDCharge.objects.filter(
        customer=customer,
        is_billed=False,
        hospital_bill__isnull=True,
    ).select_related("admission__patient")

    for charge in ipd_charges:
        admission = charge.admission
        patient = getattr(admission, "patient", None)

        add_entry(
            charge.charge_date,
            "IPD",
            get_patient_name(patient),
            f"IPD-{charge.pk}",
            f"IPD Charge - {charge.get_charge_type_display()}",
            debit=charge.amount,
        )

    # ==================================================
    # 10. BLOOD BANK CHARGES
    # Already billed charges exclude
    # ==================================================
    blood_charges = BloodBankCharge.objects.filter(
        customer=customer,
        is_billed=False,
        hospital_bill__isnull=True,
    ).select_related("patient", "blood_issue")

    for charge in blood_charges:
        patient = charge.patient

        if not patient:
            patient = getattr(
                charge.blood_issue, "patient", None
            )

        add_entry(
            charge.charge_date,
            "Blood Bank",
            get_patient_name(patient),
            f"BB-{charge.pk}",
            charge.description or "Blood Bank Charge",
            debit=charge.amount,
        )

    # ==================================================
    # 11. EMERGENCY AND OTHER SERVICE CHARGES
    # ==================================================
    additional_charges = AdditionalServiceCharge.objects.filter(
        customer=customer
    ).select_related("patient")

    for charge in additional_charges:
        service_type = str(charge.service_type).lower()

        if service_type == "emergency":
            module = "Emergency"
        else:
            module = "Other"

        add_entry(
            charge.service_date,
            module,
            get_patient_name(charge.patient),
            charge.bill_number or f"SERVICE-{charge.pk}",
            charge.description or f"{module} Service Charge",
            debit=charge.amount,
        )

    # ==================================================
    # 12. IPD / BLOOD BANK / EMERGENCY / OTHER PAYMENTS
    # ==================================================
    source_payments = BillingSourcePayment.objects.filter(
        customer=customer
    )

    source_department_names = {
        "ipd": "IPD",
        "bloodbank": "Blood Bank",
        "emergency": "Emergency",
        "other": "Other",
    }

    for payment in source_payments:
        module = source_department_names.get(
            payment.source_module,
            payment.source_module.title()
        )

        add_entry(
            payment.payment_date,
            module,
            "—",
            payment.transaction_id or (
                f"{payment.source_module.upper()}-{payment.source_id}"
            ),
            payment_description(payment.payment_method),
            credit=payment.amount,
        )

    
    # ==================================================
    # 13. COMPLETED REFUNDS
    # Refund is a debit / cash outflow
    # ==================================================
    completed_refunds = BillingRefund.objects.filter(
        customer=customer,
        status="COMPLETED",
    ).select_related("patient")

    for refund in completed_refunds:
        module = source_department_names.get(
            refund.source_module,
            str(refund.source_module).replace("_", " ").title()
        )

        add_entry(
            refund.completed_at or refund.refund_date,
            module,
            get_patient_name(refund.patient),
            f"REFUND-{refund.pk}",
            f"Refund - {refund.reason or refund.refund_method}",
            debit=refund.amount,
            )

    # ==================================================
    # 14. APPROVED DISCOUNTS
    # Discount is a credit adjustment, not cash received
    # ==================================================
    approved_discounts = BillingDiscount.objects.filter(
        customer=customer,
        status="APPROVED",
    ).select_related(
        "patient",
        "approved_by",
    )

    for discount in approved_discounts:
        module = source_department_names.get(
            discount.source_module,
            str(discount.source_module).replace("_", " ").title()
        )

        # Actual approval date; fallback to request creation date.
        discount_entry_date = (
            getattr(discount, "approved_at", None)
            or discount.created_at
        )

        add_entry(
            discount_entry_date,
            module,
            get_patient_name(discount.patient),
            discount.discount_number or f"DISCOUNT-{discount.pk}",
            (
                f"Discount Adjustment - "
                f"{discount.reason or 'Approved Discount'}"
            ),
            credit=discount.discount_amount,
        )

    # ==================================================
    # 15. HOSPITAL EXPENSES
    # Expense is a debit / cash outflow
    # ==================================================
    expenses = HospitalExpense.objects.filter(
        customer=customer
    )

    for expense in expenses:
        expense_date = (
            getattr(expense, "expense_date", None)
            or getattr(expense, "date", None)
            or getattr(expense, "created_at", None)
        )

        expense_category = (
            getattr(expense, "category", "")
            or getattr(expense, "expense_type", "")
            or "General"
        )

        expense_description = (
            getattr(expense, "description", "")
            or getattr(expense, "title", "")
            or "Hospital Expense"
        )

        expense_reference = (
            getattr(expense, "reference", "")
            or getattr(expense, "voucher_number", "")
            or f"EXP-{expense.pk}"
        )

        add_entry(
            expense_date,
            "Expenses",
            "—",
            expense_reference,
            f"{expense_category} - {expense_description}",
            debit=expense.amount,
        )

    # ==================================================
    # 16. SORT TRANSACTIONS
    # ==================================================
    entries.sort(
        key=lambda item: (
            item["date"],
            item["reference"],
            item["description"],
        )
    )

    # ==================================================
    # 17. DEPARTMENT AND SEARCH FILTERS
    # ==================================================
    base_entries = []

    for entry in entries:
        if department:
            if entry["department"].lower().replace(" ", "") != (
                department.replace(" ", "")
            ):
                continue

        if search:
            searchable = " ".join([
                str(entry["patient"]),
                str(entry["reference"]),
                str(entry["description"]),
                str(entry["department"]),
            ]).lower()

            if search.lower() not in searchable:
                continue

        base_entries.append(entry)

    # ==================================================
    # 18. OPENING BALANCE
    # ==================================================
    opening_balance = ZERO

    if start_date:
        for entry in base_entries:
            if entry["date"] < start_date:
                opening_balance += (
                    entry["debit"] - entry["credit"]
                )

    # ==================================================
    # 19. DATE FILTER
    # ==================================================
    filtered_entries = []

    for entry in base_entries:
        if start_date and entry["date"] < start_date:
            continue

        if end_date and entry["date"] > end_date:
            continue

        filtered_entries.append(entry)

    # ==================================================
    # 20. RUNNING BALANCE
    # ==================================================
    balance = opening_balance

    for entry in filtered_entries:
        balance += entry["debit"] - entry["credit"]
        entry["balance"] = balance

    # ==================================================
    # 21. TOTALS
    # ==================================================
    total_debit = sum(
        (entry["debit"] for entry in filtered_entries),
        ZERO
    )

    total_credit = sum(
        (entry["credit"] for entry in filtered_entries),
        ZERO
    )

    closing_balance = balance

    # ==================================================
    # 22. RENDER ACCOUNTS LEDGER
    # ==================================================
    return render(
        request,
        "billing/accounts_ledger.html",
        {
            "entries": filtered_entries,
            "start_date": start_value,
            "end_date": end_value,
            "department": department,
            "search": search,
            "opening_balance": opening_balance,
            "total_debit": total_debit,
            "total_credit": total_credit,
            "closing_balance": closing_balance,
        }
    )
