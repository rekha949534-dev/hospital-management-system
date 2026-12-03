
import uuid
from functools import wraps
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.hashers import check_password


from .models import (
    RadiologyTest, RadiologyBooking, RadiologyBookingTest,
    RadiologyPayment, RadiologyImageReference, RadiologyReport,
    RadiologyAuditLog,
)
from django.http import HttpResponse, JsonResponse

from hospital.models import (
    Patient,
    Doctor,
    OPDVisit,
    IPDAdmission,
)
from .forms import (
    RadiologyTestForm, RadiologyBookingForm,
    RadiologyPaymentForm, RadiologyImageReferenceForm,
    RadiologyReportForm,
)


def radiology_access(view_func):
    @wraps(view_func)
    @login_required(login_url="login")
    def wrapper(request, *args, **kwargs):
        customer = getattr(request.user, "customer", None)

        if not customer:
            raise PermissionDenied("Hospital account is not linked.")

        hospital_product = (
            customer.product == "hospital"
            or customer.products.filter(
                code="hospital", is_active=True
            ).exists()
        )

        if not hospital_product:
            raise PermissionDenied(
                "Radiology Management is available with Hospital Management."
            )

        request.radiology_customer = customer
        return view_func(request, *args, **kwargs)

    return wrapper


def audit(request, booking, action, details=""):
    RadiologyAuditLog.objects.create(
        customer=request.radiology_customer,
        booking=booking,
        user=request.user,
        action=action,
        details=details,
    )

def booking_not_cancelled(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        booking = get_booking(request, kwargs.get("pk"))

        if booking.status == "cancelled":
            messages.error(
                request,
                "This booking is cancelled. Only View Details is allowed."
            )
            return redirect(
                "radiology:booking_detail",
                pk=booking.pk
            )

        return view_func(request, *args, **kwargs)

    return wrapper

def get_booking(request, pk):
    return get_object_or_404(
        RadiologyBooking.objects.select_related(
            "patient", "test", "referring_doctor"
        ).prefetch_related(
            "booking_tests__test",
            "booking_tests__reports",
            "payments",
            "reports",
            "image_references",
        ),
        pk=pk,
        customer=request.radiology_customer,
    )




@radiology_access
def dashboard(request):
    customer = request.radiology_customer
    today = timezone.localdate()

    context = {
        "today_total": RadiologyBooking.objects.filter(
            customer=customer, booking_date=today
        ).count(),
        "pending": RadiologyBooking.objects.filter(
            customer=customer,
            status__in=[
                "requested", "scheduled", "arrived",
                "in_progress", "images_completed", "report_pending"
            ],
        ).count(),
        "completed": RadiologyBooking.objects.filter(
            customer=customer,
            status__in=["reported", "verified"],
            booking_date=today,
        ).count(),
        "tests": RadiologyTest.objects.filter(
            customer=customer, is_active=True
        ).count(),
        "recent": RadiologyBooking.objects.filter(
            customer=customer
        ).select_related("patient", "test").prefetch_related(
            "booking_tests__test"
        )[:10],
    }
    return render(request, "radiology/dashboard.html", context)




@radiology_access
def test_list(request):
    customer = request.radiology_customer

    q = request.GET.get("q", "").strip()
    modality = request.GET.get("modality", "").strip()
    status = request.GET.get("status", "all").strip()

    all_tests = RadiologyTest.objects.filter(customer=customer)

    tests = all_tests

    if q:
        tests = tests.filter(
            Q(test_name__icontains=q)
            | Q(test_code__icontains=q)
            | Q(modality__icontains=q)
            | Q(body_part__icontains=q)
        )

    if modality:
        tests = tests.filter(modality=modality)

    if status == "active":
        tests = tests.filter(is_active=True)

    elif status == "inactive":
        tests = tests.filter(is_active=False)

    tests = tests.order_by("test_name")

    return render(
        request,
        "radiology/test_list.html",
        {
            "tests": tests,
            "q": q,
            "modality": modality,
            "status": status,
            "modalities": RadiologyTest.MODALITY_CHOICES,

            # Customer-wise summary counts
            "active_count": all_tests.filter(is_active=True).count(),
            "inactive_count": all_tests.filter(is_active=False).count(),
        }
    )


@radiology_access
def test_add(request):
    form = RadiologyTestForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.customer = request.radiology_customer
        obj.save()
        messages.success(request, "Radiology test added successfully.")
        return redirect("radiology:test_list")

    return render(
        request, "radiology/test_form.html",
        {"form": form, "heading": "Add Radiology Test"}
    )


@radiology_access
def test_edit(request, pk):
    obj = get_object_or_404(
        RadiologyTest, pk=pk, customer=request.radiology_customer
    )
    form = RadiologyTestForm(request.POST or None, instance=obj)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Radiology test updated.")
        return redirect("radiology:test_list")

    return render(
        request, "radiology/test_form.html",
        {"form": form, "heading": "Edit Radiology Test"}
    )

@radiology_access
def test_detail(request, pk):
    test = get_object_or_404(
        RadiologyTest,
        pk=pk,
        customer=request.radiology_customer
    )

    return render(
        request,
        "radiology/test_detail.html",
        {"test": test}
    )


@radiology_access
@require_POST
def test_toggle_status(request, pk):
    test = get_object_or_404(
        RadiologyTest,
        pk=pk,
        customer=request.radiology_customer
    )

    test.is_active = not test.is_active
    test.save(update_fields=["is_active"])

    if test.is_active:
        messages.success(request, "Test activated successfully.")
    else:
        messages.warning(request, "Test deactivated successfully.")

    return redirect("radiology:test_list")
@radiology_access
def booking_list(request):
    customer = request.radiology_customer
    bookings = RadiologyBooking.objects.filter(
        customer=customer
    ).select_related(
        "patient", "test", "referring_doctor"
    ).prefetch_related(
        "booking_tests__test", "reports", "payments"
    ).order_by("-booking_date", "-id")

    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    modality = request.GET.get("modality", "")
    date = request.GET.get("date", "")

    if q:
        bookings = bookings.filter(
            Q(patient__patient_name__icontains=q)
            | Q(patient__patient_code__icontains=q)
            | Q(test__test_name__icontains=q)
            | Q(test__test_code__icontains=q)
            | Q(booking_tests__test__test_name__icontains=q)
            | Q(booking_tests__test__test_code__icontains=q)
        ).distinct()

    if status:
        bookings = bookings.filter(
            Q(status=status) | Q(booking_tests__status=status)
        ).distinct()

    if modality:
        bookings = bookings.filter(
            Q(test__modality=modality)
            | Q(booking_tests__test__modality=modality)
        ).distinct()

    if date:
        bookings = bookings.filter(booking_date=date)

    return render(request, "radiology/booking_list.html", {
        "bookings": bookings,
        "q": q,
        "status": status,
        "modality": modality,
        "date": date,
        "status_choices": RadiologyBooking.STATUS_CHOICES,
        "modalities": RadiologyTest.MODALITY_CHOICES,
        "heading": "Radiology Worklist",
    })



@radiology_access
def radiology_worklist(request):
    customer = request.radiology_customer

    bookings = RadiologyBooking.objects.filter(
        customer=customer
    ).exclude(
        status="cancelled"
    ).select_related(
        "patient", "test", "referring_doctor"
    ).prefetch_related(
        "booking_tests__test", "reports", "payments"
    ).order_by(
        "booking_date", "appointment_slot", "id"
    )

    # Search and Filters
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    modality = request.GET.get("modality", "").strip()
    date = request.GET.get("date", "").strip()
    priority = request.GET.get("priority", "").strip()

    if q:
        bookings = bookings.filter(
            Q(patient__patient_name__icontains=q)
            | Q(patient__patient_code__icontains=q)
            | Q(test__test_name__icontains=q)
            | Q(test__test_code__icontains=q)
            | Q(booking_tests__test__test_name__icontains=q)
            | Q(booking_tests__test__test_code__icontains=q)
        ).distinct()

    if status:
        bookings = bookings.filter(status=status)

    if modality:
        bookings = bookings.filter(
            Q(test__modality=modality)
            | Q(booking_tests__test__modality=modality)
        ).distinct()

    if date:
        bookings = bookings.filter(booking_date=date)

    if priority:
        bookings = bookings.filter(priority=priority)

    # Summary Cards Counts
    pending_count = bookings.filter(
        status__in=["requested", "scheduled", "arrived"]
    ).count()

    progress_count = bookings.filter(
        status="in_progress"
    ).count()

    # Find actual Urgent / Emergency values from model choices
    priority_choices = RadiologyBooking._meta.get_field(
        "priority"
    ).choices

    urgent_values = [
        value for value, label in priority_choices
        if any(
            word in str(label).lower()
            for word in ["urgent", "emergency"]
        )
    ]

    priority_count = bookings.filter(
        priority__in=urgent_values
    ).count()

    return render(request, "radiology/worklist.html", {
        "bookings": bookings,
        "q": q,
        "status": status,
        "modality": modality,
        "date": date,
        "priority": priority,

        "pending_count": pending_count,
        "priority_count": priority_count,
        "progress_count": progress_count,

        "status_choices": [
            item for item in RadiologyBooking.STATUS_CHOICES
            if item[0] != "cancelled"
        ],
        "modalities": RadiologyTest.MODALITY_CHOICES,
        "priority_choices": priority_choices,
    })



@radiology_access
def booking_add(request):
    customer = request.radiology_customer

    form = RadiologyBookingForm(request.POST or None)

    # Set tenant before form validation
    form.instance.customer = customer

    # Tenant-wise dropdown filtering
    form.fields["patient"].queryset = Patient.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("patient_name")

    form.fields["tests"].queryset = RadiologyTest.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("test_name")

    form.fields["referring_doctor"].queryset = Doctor.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("doctor_name")

    form.fields["opd_visit"].queryset = OPDVisit.objects.none()
    form.fields["ipd_admission"].queryset = IPDAdmission.objects.none()

    form.fields["repeat_of"].queryset = RadiologyBooking.objects.filter(
        customer=customer
    ).select_related("patient")

    # Load OPD/IPD visits for selected patient
    patient_id = (
        request.POST.get("patient")
        if request.method == "POST"
        else request.GET.get("patient")
    )

    if patient_id and str(patient_id).isdigit():
        selected_patient = Patient.objects.filter(
            pk=patient_id,
            customer=customer,
            is_active=True
        ).first()

        if selected_patient:
            form.fields["opd_visit"].queryset = OPDVisit.objects.filter(
                customer=customer,
                patient=selected_patient
            )

            form.fields["ipd_admission"].queryset = IPDAdmission.objects.filter(
                customer=customer,
                patient=selected_patient
            )

    # IMPORTANT:
    # Calculate selected tests total BEFORE form.is_valid()
    if request.method == "POST":

        selected_test_ids = request.POST.getlist("tests")

        validation_tests = RadiologyTest.objects.filter(
            customer=customer,
            is_active=True,
            pk__in=selected_test_ids
        )

        validation_total = sum(
            (test.charge for test in validation_tests),
            Decimal("0.00")
        )

        # Model clean() needs charge before checking discount
        form.instance.customer = customer
        form.instance.charge = validation_total

    if request.method == "POST" and form.is_valid():

        selected_tests = list(form.cleaned_data["tests"])

        total_amount = sum(
            (test.charge for test in selected_tests),
            Decimal("0.00")
        )

        discount = form.cleaned_data.get("discount") or Decimal("0.00")

        try:
            paid_amount = Decimal(
                request.POST.get("paid_amount") or "0"
            )
        except (InvalidOperation, TypeError, ValueError):
            paid_amount = None

        payment_method = request.POST.get("payment_method", "cash")
        transaction_id = request.POST.get("transaction_id", "").strip()
        payment_remarks = request.POST.get("payment_remarks", "").strip()

        if paid_amount is None or not paid_amount.is_finite():
            form.add_error(None, "Enter a valid Paid Amount.")

        elif paid_amount < 0:
            form.add_error(None, "Paid amount cannot be negative.")

        elif discount < 0 or discount > total_amount:
            form.add_error(
                "discount",
                "Discount cannot exceed the total amount."
            )

        elif paid_amount > total_amount - discount:
            form.add_error(
                None,
                "Paid amount cannot exceed the net amount."
            )

        elif payment_method not in dict(RadiologyPayment.METHOD_CHOICES):
            form.add_error(None, "Invalid payment method.")

        else:
            try:
                with transaction.atomic():

                    obj = form.save(commit=False)

                    obj.customer = customer
                    obj.created_by = request.user
                    obj.test = selected_tests[0]
                    obj.charge = total_amount
                    obj.discount = discount

                    # Final model validation
                    obj.full_clean()
                    obj.save()

                    # Save all selected tests
                    for selected_test in selected_tests:
                        item = RadiologyBookingTest(
                            customer=customer,
                            booking=obj,
                            test=selected_test,
                            charge=selected_test.charge,
                            status="requested",
                        )

                        item.full_clean()
                        item.save()

                    # Save initial payment
                    if paid_amount > 0:
                        payment = RadiologyPayment.objects.create(
                            customer=customer,
                            booking=obj,
                            amount=paid_amount,
                            payment_method=payment_method,
                            receipt_number=f"RAD-{uuid4().hex[:16].upper()}",
                            transaction_id=transaction_id,
                            remarks=payment_remarks or "Initial booking payment",
                            received_by=request.user,
                        )

                        obj.receipt_number = payment.receipt_number
                        obj.save(update_fields=["receipt_number"])

                    audit(
                        request,
                        obj,
                        "Booking Created",
                        f"{len(selected_tests)} test(s); Total ₹{total_amount}"
                    )

                messages.success(
                    request,
                    "Radiology booking created successfully."
                )

                return redirect(
                    "radiology:booking_detail",
                    pk=obj.pk
                )

            except ValidationError as exc:
                form.add_error(None, exc)

    return render(request, "radiology/booking_form.html", {
        "form": form,
        "heading": "New Radiology Booking",
        "test_catalogue": list(
            RadiologyTest.objects.filter(
                customer=customer,
                is_active=True
            ).values(
                "id",
                "test_name",
                "test_code",
                "modality",
                "body_part",
                "charge"
            )
        ),
    })



@radiology_access
def patient_details_api(request, patient_id):
    customer = request.radiology_customer

    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=customer,
        is_active=True
    )

    opd_visits = OPDVisit.objects.filter(
        customer=customer,
        patient=patient
    ).order_by("-visit_date", "-created_at")

    ipd_admissions = IPDAdmission.objects.filter(
        customer=customer,
        patient=patient
    ).select_related("doctor").order_by("-admission_date")

    doctor = patient.referred_doctor

    opd_data = []
    for visit in opd_visits:
        indication_parts = [
            visit.chief_complaint,
            visit.symptoms,
            visit.diagnosis,
        ]

        indication = " | ".join(
            part.strip()
            for part in indication_parts
            if part and part.strip()
        )

        opd_data.append({
            "id": visit.id,
            "number": visit.opd_number,
            "date": visit.visit_date.strftime("%d-%m-%Y"),
            "indication": indication,
        })

    ipd_data = []
    for admission in ipd_admissions:
        ipd_data.append({
            "id": admission.id,
            "number": admission.admission_number,
            "date": admission.admission_date.strftime("%d-%m-%Y"),
            "indication": " | ".join(
                part.strip()
                for part in [
                    admission.admission_reason,
                    admission.diagnosis,
                ]
                if part and part.strip()
            ),
            "doctor_id": admission.doctor_id or "",
            "doctor_name": (
                admission.doctor.doctor_name
                if admission.doctor else ""
            ),
        })

    return JsonResponse({
        "success": True,

        "patient": {
            "id": patient.id,
            "patient_code": patient.patient_code,
            "title": patient.title,
            "name": patient.patient_name,
            "age": patient.age or "",
            "date_of_birth": (
                patient.date_of_birth.strftime("%d-%m-%Y")
                if patient.date_of_birth else ""
            ),
            "gender": patient.get_gender_display(),
            "phone": patient.phone,
            "email": patient.email,
            "address": patient.address,
            "blood_group": patient.blood_group,
            "emergency_contact": patient.emergency_contact,
            "allergies": patient.allergies,
            "medical_history": patient.medical_history,
            "doctor_id": patient.referred_doctor_id or "",
            "doctor_name": (
                doctor.doctor_name if doctor else ""
            ),
        },

        "opd_visits": opd_data,
        "ipd_admissions": ipd_data,
    })




@radiology_access
def booking_print(request, pk):
    booking = get_booking(request, pk)
    from hospital.models import HospitalProfile
    profile = HospitalProfile.objects.filter(
        customer=request.radiology_customer
    ).first()
    return render(request, "radiology/booking_print.html", {
        "booking": booking,
        "profile": profile,
    })


@radiology_access
def booking_detail(request, pk):
    booking = get_booking(request, pk)
    image_form = RadiologyImageReferenceForm()
    payment_form = RadiologyPaymentForm()
    booking_tests = booking.booking_tests.select_related("test").all()
    reports = booking.reports.select_related("booking_test", "radiologist", "verified_by").all()
    payments = booking.payments.select_related("received_by").all()

    return render(request, "radiology/booking_detail.html", {
        "booking": booking,
        "booking_tests": booking_tests,
        "image_form": image_form,
        "payment_form": payment_form,
        "reports": reports,
        "payments": payments,
        "audit_logs": booking.audit_logs.all()[:20],
    })



@radiology_access
@booking_not_cancelled
@require_POST
def report_delete_selected(request, pk):
    booking = get_booking(request, pk)

    report_ids = request.POST.getlist("report_ids")

    if not report_ids:
        messages.warning(request, "Please select at least one report.")
        return redirect("radiology:booking_detail", pk=booking.pk)

    reports = RadiologyReport.objects.filter(
        booking_test__booking=booking,
        id__in=report_ids
    )

    count = reports.count()

    if count == 0:
        messages.warning(request, "No matching reports were selected.")
        return redirect("radiology:booking_detail", pk=booking.pk)

    reports.delete()

    audit(
        request,
        booking,
        "REPORTS DELETED",
        f"{count} selected report(s) deleted."
    )

    messages.success(request, f"{count} report(s) deleted successfully.")

    return redirect("radiology:booking_detail", pk=booking.pk)


@radiology_access
@booking_not_cancelled
@require_POST
def booking_status(request, pk):
    booking = get_booking(request, pk)
    new_status = request.POST.get("status")
    valid_statuses = dict(RadiologyBooking.STATUS_CHOICES)

    if new_status not in valid_statuses:
        messages.error(request, "Invalid status.")
        return redirect("radiology:booking_detail", pk=pk)

    old_status = booking.get_status_display()
    booking.status = new_status
    update_fields = ["status", "updated_at"]

    if new_status == "in_progress" and not booking.scan_started_at:
        booking.scan_started_at = timezone.now()
        update_fields.append("scan_started_at")
    if new_status == "images_completed":
        booking.scan_completed_at = timezone.now()
        update_fields.append("scan_completed_at")

    booking.save(update_fields=update_fields)
    # Keep all test rows aligned when the whole booking status is changed.
    booking.booking_tests.update(status=new_status)
    audit(request, booking, "Booking Status Changed",
          f"{old_status} to {valid_statuses[new_status]}")
    messages.success(request, "Booking status updated.")
    return redirect("radiology:booking_detail", pk=pk)



@radiology_access
@booking_not_cancelled
@require_POST
def upload_image_reference(request, pk):
    booking = get_booking(request, pk)
    form = RadiologyImageReferenceForm(
        request.POST, request.FILES
    )

    uploaded_file = request.FILES.get("image_file")

    if uploaded_file and uploaded_file.size > 20 * 1024 * 1024:
        messages.error(request, "File size cannot exceed 20 MB.")
        return redirect("radiology:booking_detail", pk=pk)

    if form.is_valid():
        obj = form.save(commit=False)
        obj.customer = request.radiology_customer
        obj.booking = booking
        obj.uploaded_by = request.user
        obj.save()
        audit(request, booking, "Image/PACS Reference Added")
        messages.success(request, "Image reference saved.")
    else:
        messages.error(request, "Please enter a file or DICOM/PACS reference.")

    return redirect("radiology:booking_detail", pk=pk)



@radiology_access
@booking_not_cancelled
@require_POST
def add_payment(request, pk):
    booking = get_booking(request, pk)
    form = RadiologyPaymentForm(request.POST)

    if not form.is_valid():
        messages.error(request, "Please check payment details.")
        return redirect("radiology:booking_detail", pk=pk)

    obj = form.save(commit=False)
    obj.customer = request.radiology_customer
    obj.booking = booking
    obj.received_by = request.user
    obj.receipt_number = "RAD-" + uuid.uuid4().hex[:16].upper()

    if obj.amount <= 0 or obj.amount > booking.due_amount:
        messages.error(
            request,
            f"Enter a payment greater than zero and not more than due ₹{booking.due_amount}."
        )
        return redirect("radiology:booking_detail", pk=pk)

    with transaction.atomic():
        obj.save()
        booking.receipt_number = obj.receipt_number
        booking.save(update_fields=["receipt_number", "updated_at"])
        audit(request, booking, "Payment Received",
              f"₹{obj.amount}; Receipt {obj.receipt_number}")

    messages.success(request, "Payment received successfully.")
    return redirect("radiology:payment_receipt", pk=booking.pk, payment_id=obj.pk)




@radiology_access
@booking_not_cancelled
def report_edit(request, pk):
    """Legacy booking-level report entry, retained for old bookings."""

    booking = get_booking(request, pk)

    report = booking.reports.filter(
        booking_test__isnull=True,
        status="draft"
    ).first()

    if not report:
        latest = booking.reports.filter(
            booking_test__isnull=True
        ).first()

        if latest and latest.status == "final":
            messages.error(
                request,
                "Finalized report cannot be edited. Use Create Amendment."
            )
            return redirect("radiology:booking_detail", pk=pk)

        latest_version = booking.reports.filter(
            booking_test__isnull=True
        ).order_by("-version").first()

        report = RadiologyReport(
            customer=request.radiology_customer,
            booking=booking,
            version=(latest_version.version + 1) if latest_version else 1,
        )

    form = RadiologyReportForm(
        request.POST or None,
        instance=report
    )

    if request.method == "POST" and form.is_valid():

        obj = form.save(commit=False)
        obj.customer = request.radiology_customer
        obj.booking = booking
        obj.booking_test = None
        obj.radiologist = request.user

        obj.full_clean()
        obj.save()

        audit(
            request,
            booking,
            "Booking Report Draft Saved",
            f"Version {obj.version}"
        )

        messages.success(request, "Report draft saved.")

        return redirect(
            "radiology:booking_detail",
            pk=pk
        )

    return render(request, "radiology/report_form.html", {
        "form": form,
        "booking": booking,
        "booking_test": None,
        "heading": "Radiology Report",
    })

@radiology_access
@booking_not_cancelled
def report_edit_test(request, pk, booking_test_id):
    booking = get_booking(request, pk)
    booking_test = get_object_or_404(
        RadiologyBookingTest.objects.select_related("test"),
        pk=booking_test_id,
        booking=booking,
        customer=request.radiology_customer,
    )

    report = booking_test.reports.filter(status="draft").first()
    if not report:
        latest = booking_test.reports.first()
        if latest and latest.status == "final":
            messages.error(request, "Finalized report cannot be edited. Use Create Amendment.")
            return redirect("radiology:booking_detail", pk=pk)
        report = RadiologyReport(
            customer=request.radiology_customer,
            booking=booking,
            booking_test=booking_test,
            version=(latest.version + 1) if latest else 1,
        )

    form = RadiologyReportForm(request.POST or None, instance=report)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.customer = request.radiology_customer
        obj.booking = booking
        obj.booking_test = booking_test
        obj.radiologist = request.user
        obj.full_clean()
        obj.save()
        booking_test.status = "report_pending"
        booking_test.save(update_fields=["status"])
        booking.status = "report_pending"
        booking.save(update_fields=["status", "updated_at"])
        audit(request, booking, "Test Report Draft Saved",
              f"{booking_test.test.test_name}; Version {obj.version}")
        messages.success(request, "Test report draft saved.")
        return redirect("radiology:booking_detail", pk=pk)

    return render(request, "radiology/report_form.html", {
        "form": form,
        "booking": booking,
        "booking_test": booking_test,
        "heading": f"Radiology Report - {booking_test.test.test_name}",
    })



@radiology_access
@booking_not_cancelled
@require_POST
def booking_test_status(request, pk, booking_test_id):

    booking = get_booking(request, pk)

    # Prevent changes in cancelled booking
    if booking.status == "cancelled":
        messages.error(
            request,
            "Cancelled booking cannot be modified."
        )
        return redirect("radiology:booking_detail", pk=pk)

    item = get_object_or_404(
        RadiologyBookingTest,
        pk=booking_test_id,
        booking=booking,
        customer=request.radiology_customer,
    )

    # Prevent changes in cancelled individual test
    if item.status == "cancelled":
        messages.error(
            request,
            "Cancelled test cannot be modified."
        )
        return redirect("radiology:booking_detail", pk=pk)

    new_status = request.POST.get("status", "").strip()

    valid_statuses = dict(
        RadiologyBookingTest.STATUS_CHOICES
    )

    # Validate status
    if new_status and new_status not in valid_statuses:
        messages.error(request, "Invalid test status.")
        return redirect("radiology:booking_detail", pk=pk)

    if new_status == "cancelled":
        messages.error(
            request,
            "Individual test cancellation is not allowed here."
        )
        return redirect("radiology:booking_detail", pk=pk)

    fields = []
    changes = []

    # Individual Test Status
    if new_status and new_status != item.status:

        old_status = item.get_status_display()

        item.status = new_status
        fields.append("status")

        changes.append(
            f"Status: {old_status} to {valid_statuses[new_status]}"
        )

        if (
            new_status == "in_progress"
            and not item.scan_started_at
        ):
            item.scan_started_at = timezone.now()
            fields.append("scan_started_at")

        if (
            new_status == "images_completed"
            and not item.scan_completed_at
        ):
            item.scan_completed_at = timezone.now()
            fields.append("scan_completed_at")

    # Technician Assignment
    if "technician_name" in request.POST:

        technician_name = request.POST.get(
            "technician_name", ""
        ).strip()

        if len(technician_name) > 150:
            messages.error(
                request,
                "Technician name cannot exceed 150 characters."
            )
            return redirect("radiology:booking_detail", pk=pk)

        if technician_name != item.technician_name:

            item.technician_name = technician_name
            fields.append("technician_name")

            changes.append(
                f"Technician: {technician_name or 'Unassigned'}"
            )

    # Room / Equipment Assignment
    if "room_equipment" in request.POST:

        room_equipment = request.POST.get(
            "room_equipment", ""
        ).strip()

        if len(room_equipment) > 150:
            messages.error(
                request,
                "Room / Equipment cannot exceed 150 characters."
            )
            return redirect("radiology:booking_detail", pk=pk)

        if room_equipment != item.room_equipment:

            item.room_equipment = room_equipment
            fields.append("room_equipment")

            changes.append(
                f"Room / Equipment: {room_equipment or 'Not Assigned'}"
            )

    # Operational Notes
    if "operational_notes" in request.POST:

        operational_notes = request.POST.get(
            "operational_notes", ""
        ).strip()

        if operational_notes != item.operational_notes:

            item.operational_notes = operational_notes
            fields.append("operational_notes")

            changes.append("Operational notes updated")

    # Save Individual Test
    if fields:

        item.save(update_fields=list(set(fields)))

        audit(
            request,
            booking,
            "Individual Test Updated",
            f"{item.test.test_name}: " + "; ".join(changes)
        )

    # Calculate Overall Booking Status
    statuses = list(
        booking.booking_tests.exclude(
            status="cancelled"
        ).values_list("status", flat=True)
    )

    if not statuses:

        if booking.booking_tests.filter(
            status="cancelled"
        ).exists():
            booking.status = "cancelled"
        else:
            booking.status = "requested"

    elif all(s == "verified" for s in statuses):
        booking.status = "verified"

    elif all(
        s in ("reported", "verified")
        for s in statuses
    ):
        booking.status = "reported"

    elif any(s == "in_progress" for s in statuses):
        booking.status = "in_progress"

    elif any(s == "images_completed" for s in statuses):
        booking.status = "images_completed"

    elif any(s == "arrived" for s in statuses):
        booking.status = "arrived"

    elif any(s == "scheduled" for s in statuses):
        booking.status = "scheduled"

    else:
        booking.status = "requested"

    booking.save(
        update_fields=["status", "updated_at"]
    )

    if fields:
        messages.success(
            request,
            "Test details updated successfully."
        )
    else:
        messages.info(
            request,
            "No changes were made."
        )

    return redirect(
        "radiology:booking_detail",
        pk=pk
    )


@radiology_access
@booking_not_cancelled
@require_POST
def report_finalize(request, pk, report_id):
    booking = get_booking(request, pk)
    report = get_object_or_404(
        RadiologyReport,
        pk=report_id,
        booking=booking,
        customer=request.radiology_customer,
    )

    if report.status == "final":
        messages.error(request, "This report is already finalized.")
        return redirect("radiology:booking_detail", pk=pk)

    if not report.findings.strip() or not report.impression.strip():
        messages.error(request, "Findings and Impression are required.")
        if report.booking_test_id:
            return redirect("radiology:report_edit_test",
                            pk=pk, booking_test_id=report.booking_test_id)
        return redirect("radiology:report_edit", pk=pk)

    report.status = "final"
    report.verified_by = request.user
    report.verified_at = timezone.now()
    report.full_clean()
    report.save()

    if report.booking_test_id:
        item = report.booking_test
        item.status = "verified"
        item.save(update_fields=["status"])
        remaining = booking.booking_tests.exclude(status="cancelled").exclude(status="verified").exists()
        if not remaining:
            booking.status = "verified"
        elif not booking.booking_tests.exclude(status="cancelled").exclude(
            status__in=["reported", "verified"]
        ).exists():
            booking.status = "reported"
        else:
            booking.status = "report_pending"
    else:
        booking.status = "verified"

    booking.save(update_fields=["status", "updated_at"])
    audit(request, booking, "Report Finalized",
          f"Version {report.version}" +
          (f" - {report.booking_test.test.test_name}" if report.booking_test_id else ""))

    messages.success(request, "Report finalized successfully.")
    return redirect("radiology:report_print", pk=pk, report_id=report.pk)



@radiology_access
@booking_not_cancelled
def report_amend(request, pk):
    booking = get_booking(request, pk)
    latest = booking.reports.filter(booking_test__isnull=True).first()

    if not latest or latest.status != "final":
        messages.error(request, "Only a finalized report can be amended.")
        return redirect("radiology:booking_detail", pk=pk)

    report = RadiologyReport.objects.create(
        customer=request.radiology_customer,
        booking=booking,
        version=latest.version + 1,
        clinical_details=latest.clinical_details,
        technique=latest.technique,
        findings=latest.findings,
        impression=latest.impression,
        recommendation=latest.recommendation,
        radiologist=request.user,
        status="draft",
    )

    audit(request, booking, "Report Amendment Created",
          f"New version {report.version}")

    return redirect("radiology:report_edit", pk=booking.pk)



@radiology_access
@booking_not_cancelled
def report_amend_test(request, pk, booking_test_id):
    booking = get_booking(request, pk)
    item = get_object_or_404(
        RadiologyBookingTest.objects.select_related("test"),
        pk=booking_test_id,
        booking=booking,
        customer=request.radiology_customer,
    )
    latest = item.reports.first()
    if not latest or latest.status != "final":
        messages.error(request, "Only a finalized test report can be amended.")
        return redirect("radiology:booking_detail", pk=pk)

    report = RadiologyReport.objects.create(
        customer=request.radiology_customer,
        booking=booking,
        booking_test=item,
        version=latest.version + 1,
        clinical_details=latest.clinical_details,
        technique=latest.technique,
        findings=latest.findings,
        impression=latest.impression,
        recommendation=latest.recommendation,
        radiologist=request.user,
        status="draft",
    )
    item.status = "report_pending"
    item.save(update_fields=["status"])
    booking.status = "report_pending"
    booking.save(update_fields=["status", "updated_at"])
    audit(request, booking, "Test Report Amendment Created",
          f"{item.test.test_name}; Version {report.version}")
    return redirect("radiology:report_edit_test",
                    pk=pk, booking_test_id=item.pk)


@radiology_access
def report_print(request, pk, report_id):

    booking = get_booking(request, pk)

    report = get_object_or_404(
        RadiologyReport,
        pk=report_id,
        booking=booking,
        customer=request.radiology_customer,
    )

    from hospital.models import (
        HospitalProfile,
        RadiologyPrintSettings,
    )

    customer = request.radiology_customer

    profile = HospitalProfile.objects.filter(
        customer=customer
    ).first()

    radiology_settings = RadiologyPrintSettings.objects.filter(
        customer=customer
    ).first()

    return render(request, "radiology/report_print.html", {
        "booking": booking,
        "report": report,
        "profile": profile,
        "radiology_settings": radiology_settings,
    })



@radiology_access
def payment_receipt(request, pk, payment_id):
    booking = get_booking(request, pk)
    payment = get_object_or_404(
        RadiologyPayment,
        pk=payment_id,
        booking=booking,
        customer=request.radiology_customer,
    )
    from hospital.models import HospitalProfile
    profile = HospitalProfile.objects.filter(
        customer=request.radiology_customer
    ).first()
    return render(request, "radiology/payment_receipt.html", {
        "booking": booking,
        "payment": payment,
        "profile": profile,
    })


@radiology_access
def patient_history(request, patient_id):
    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=request.radiology_customer,
    )
    bookings = RadiologyBooking.objects.filter(
        customer=request.radiology_customer,
        patient=patient,
    ).select_related("test").prefetch_related(
        "booking_tests__test", "reports", "payments"
    )

    return render(request, "radiology/booking_list.html", {
        "bookings": bookings,
        "q": "", "status": "", "modality": "",
        "status_choices": RadiologyBooking.STATUS_CHOICES,
        "modalities": RadiologyTest.MODALITY_CHOICES,
        "heading": f"Radiology History: {patient.patient_name}",
    })


@radiology_access
def daily_register(request):
    customer = request.radiology_customer
    date = request.GET.get("date") or timezone.localdate()

    bookings = RadiologyBooking.objects.filter(
        customer=customer,
        booking_date=date,
    ).select_related("patient", "test").prefetch_related(
        "booking_tests__test", "reports", "payments"
    )

    return render(request, "radiology/booking_list.html", {
        "bookings": bookings,
        "q": "", "status": "", "modality": "",
        "status_choices": RadiologyBooking.STATUS_CHOICES,
        "modalities": RadiologyTest.MODALITY_CHOICES,
        "heading": "Daily Radiology Register",
        "date": date,
    })

@radiology_access
def booking_edit(request, pk):
    booking = get_booking(request, pk)
    customer = request.radiology_customer

    if booking.status == "cancelled":
        messages.error(request, "Cancelled booking cannot be edited.")
        return redirect("radiology:booking_detail", pk=booking.pk)

    old_items = list(booking.booking_tests.select_related("test").all())
    old_item_map = {item.test_id: item for item in old_items}

    # Legacy booking: old single test is treated as an existing test.
    if not old_items and booking.test_id:
        old_item_map[booking.test_id] = None

    if request.method == "POST":
        form = RadiologyBookingForm(request.POST, instance=booking)
    else:
        form = RadiologyBookingForm(instance=booking)
        if old_items:
            form.initial["tests"] = [item.test_id for item in old_items]
        elif booking.test_id:
            form.initial["tests"] = [booking.test_id]

    # Keep every dropdown restricted to this hospital/customer.
    form.fields["patient"].queryset = Patient.objects.filter(customer=customer)
    form.fields["tests"].queryset = RadiologyTest.objects.filter(
        customer=customer
    ).filter(
        Q(is_active=True) | Q(pk__in=list(old_item_map.keys()))
    )
    form.fields["referring_doctor"].queryset = Doctor.objects.filter(
        customer=customer
    )
    form.fields["opd_visit"].queryset = OPDVisit.objects.filter(
        customer=customer
    )
    form.fields["ipd_admission"].queryset = IPDAdmission.objects.filter(
        customer=customer
    )
    form.fields["repeat_of"].queryset = RadiologyBooking.objects.filter(
        customer=customer
    ).exclude(pk=booking.pk)

    if request.method == "POST" and form.is_valid():
        selected_tests = list(form.cleaned_data["tests"])

        if not selected_tests:
            form.add_error("tests", "Please select at least one test.")
        else:
            selected_ids = {test.pk for test in selected_tests}
            removed_ids = set(old_item_map.keys()) - selected_ids

            # A test with a report or scan activity cannot be removed.
            protected_removals = []
            for item in old_items:
                if item.test_id in removed_ids:
                    has_reports = item.reports.exists()
                    has_scan_activity = bool(
                        item.scan_started_at
                        or item.scan_completed_at
                        or item.status != "requested"
                    )
                    if has_reports or has_scan_activity:
                        protected_removals.append(item.test.test_name)

            if protected_removals:
                form.add_error(
                    "tests",
                    "These tests cannot be removed because scan activity "
                    "or reports already exist: "
                    + ", ".join(protected_removals)
                )
            else:
                # Keep existing test charges unchanged.
                # Newly added tests use their current catalogue charge.
                total_charge = Decimal("0.00")
                test_charges = {}

                for test in selected_tests:
                    old_item = old_item_map.get(test.pk)

                    if old_item is not None:
                        test_charge = old_item.charge
                    elif test.pk == booking.test_id and not old_items:
                        test_charge = booking.charge
                    else:
                        test_charge = test.charge

                    test_charge = Decimal(str(test_charge))
                    test_charges[test.pk] = test_charge
                    total_charge += test_charge

                discount = Decimal(str(form.cleaned_data.get("discount") or 0))
                net_amount = max(total_charge - discount, Decimal("0.00"))

                if discount > total_charge:
                    form.add_error("discount", "Discount cannot exceed total charge.")
                elif net_amount < booking.total_paid:
                    form.add_error(
                        "discount",
                        "Net amount cannot be less than the payment already received."
                    )
                else:
                    try:
                        with transaction.atomic():
                            edited_booking = form.save(commit=False)
                            edited_booking.customer = customer
                            edited_booking.test = selected_tests[0]
                            edited_booking.charge = total_charge
                            edited_booking.full_clean()
                            edited_booking.save()
                            form.save_m2m()

                            # Remove only unstarted, unreported test rows.
                            for item in old_items:
                                if item.test_id in removed_ids:
                                    item.delete()

                            # Add newly selected tests. Existing rows and their
                            # statuses/reports remain unchanged.
                            existing_ids = set(old_item_map.keys())

                            for test in selected_tests:
                                if test.pk not in existing_ids:
                                    RadiologyBookingTest.objects.create(
                                        customer=customer,
                                        booking=edited_booking,
                                        test=test,
                                        charge=test_charges[test.pk],
                                    )

                            audit(
                                request,
                                edited_booking,
                                "Booking Edited",
                                "Booking details and selected tests updated."
                            )

                        messages.success(request, "Radiology booking updated successfully.")
                        return redirect(
                            "radiology:booking_detail",
                            pk=edited_booking.pk
                        )

                    except ValidationError as exc:
                        form.add_error(None, exc)

    return render(
        request,
        "radiology/booking_form.html",
        {
            "form": form,
            "heading": "Edit Radiology Booking",
            "test_catalogue": list(
    RadiologyTest.objects.filter(
        customer=customer,
        is_active=True
    ).values(
        "id",
        "test_name",
        "test_code",
        "modality",
        "body_part",
        "charge"
    )
),
            "booking": booking,
            "is_edit": True,
        }
    )


@radiology_access
@require_POST
def booking_cancel(request, pk):
    booking = get_booking(request, pk)
    customer = request.radiology_customer

    if booking.status == "cancelled":
        messages.info(request, "This booking is already cancelled.")
        return redirect("radiology:booking_detail", pk=booking.pk)

    reason = (request.POST.get("cancel_reason") or "").strip()

    with transaction.atomic():
        booking.status = "cancelled"
        booking.save(update_fields=["status", "updated_at"])

        booking.booking_tests.update(status="cancelled")

        details = "Booking cancelled."
        if reason:
            details += " Reason: " + reason

        audit(
            request,
            booking,
            "Booking Cancelled",
            details
        )

    messages.success(request, "Radiology booking cancelled successfully.")
    return redirect("radiology:booking_detail", pk=booking.pk)
