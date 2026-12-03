
from django.db import models
from django.utils.dateparse import parse_date
from django.db.models import Prefetch
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q
from django.db import IntegrityError, transaction
from django.contrib.auth import authenticate
from django.utils import timezone
from decimal import Decimal, InvalidOperation
from django.forms import formset_factory
from django.core.exceptions import ValidationError
from django.utils.http import url_has_allowed_host_and_scheme

from .models import (
    Patient,
    Doctor,
    OPDVisit,
    Bill,
    BillItem,
    Room,
    Bed,
    IPDAdmission,
    PatientPrintSettings,
    HospitalProfile,
    IPDBedTransfer,
    Appointment,
    RadiologyPrintSettings,
)

from .forms import (
    RoomForm,
    BedForm,
    IPDAdmissionForm,
    IPDDischargeForm,
    BillForm,
    BillItemForm,
    DoctorForm,
    PatientForm,
    OPDVisitForm,
    PatientPrintSettingsForm,
    HospitalProfileForm,
    IPDBedTransferForm,
    AppointmentForm,
    RadiologyPrintSettingsForm,
)

def get_hospital_customer(request):
    customer = getattr(request.user, "customer", None)

    if customer is None:
        return None

    if not customer.products.filter(
        code="hospital",
        is_active=True
    ).exists():
        return None

    return customer


@login_required(login_url="login")
def hospital_dashboard(request):

    if request.user.is_software_owner:
        return redirect("owner_dashboard")

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    today = timezone.localdate()

    # Total Active Patients
    total_patients = Patient.objects.filter(
        customer=customer,
        is_active=True
    ).count()

    # Total Active Doctors
    total_doctors = Doctor.objects.filter(
        customer=customer,
        is_active=True
    ).count()

    # Today's OPD
    today_opd = OPDVisit.objects.filter(
    customer=customer,
    created_at__date=today
    ).count()
    context = {
        "customer": customer,
        "total_patients": total_patients,
        "total_doctors": total_doctors,
        "today_opd": today_opd,
    }

    return render(
        request,
        "hospital/dashboard.html",
        context
    )

@login_required(login_url="login")
def doctor_list(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    doctors = Doctor.objects.filter(customer=customer)
    search = request.GET.get("search", "").strip()

    if search:
       
        doctors = doctors.filter(
            Q(doctor_name__icontains=search) |
            Q(phone__icontains=search)
        )

    return render(request, "hospital/doctor_list.html", {
        "doctors": doctors,
        "search": search,
    })


@login_required(login_url="login")
def add_doctor(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":
        form = DoctorForm(request.POST)

        if form.is_valid():
            doctor = form.save(commit=False)
            doctor.customer = customer
            doctor.save()

            messages.success(request, "Doctor added successfully.")
            return redirect("doctor_list")
    else:
        form = DoctorForm()

    return render(request, "hospital/add_doctor.html", {
        "form": form,
    })


@login_required(login_url="login")
def edit_doctor(request, doctor_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    doctor = get_object_or_404(
        Doctor,
        pk=doctor_id,
        customer=customer
    )

    if request.method == "POST":
        form = DoctorForm(request.POST, instance=doctor)

        if form.is_valid():
            form.save()
            messages.success(request, "Doctor details updated successfully.")
            return redirect("doctor_list")
    else:
        form = DoctorForm(instance=doctor)

    return render(request, "hospital/edit_doctor.html", {
        "form": form,
        "doctor": doctor,
    })


@login_required(login_url="login")
def delete_doctor(request, doctor_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    doctor = get_object_or_404(
        Doctor,
        pk=doctor_id,
        customer=customer
    )

    if request.method == "POST":
        doctor.delete()
        messages.success(request, "Doctor deleted successfully.")

    return redirect("doctor_list")
@login_required(login_url="login")
def view_doctor(request, doctor_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    doctor = get_object_or_404(
        Doctor,
        pk=doctor_id,
        customer=customer
    )

    return render(request, "hospital/view_doctor.html", {
        "doctor": doctor,
    })


@login_required(login_url="login")
def patient_list(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patients = Patient.objects.filter(customer=customer)

    search = request.GET.get("search", "").strip()

    if search:
        from django.db.models import Q

        patients = patients.filter(
            Q(patient_code__icontains=search) |
            Q(patient_name__icontains=search) |
            Q(phone__icontains=search)
        )

    return render(request, "hospital/patient_list.html", {
        "patients": patients,
        "search": search,
    })


@login_required(login_url="login")
@transaction.atomic
def add_patient(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    # GET ya POST se next URL lena
    next_url = (
        request.POST.get("next", "").strip()
        or request.GET.get("next", "").strip()
    )

    # Sirf isi website ke safe URLs par redirect allow karein
    safe_next_url = ""

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        safe_next_url = next_url

    if request.method == "POST":
        form = PatientForm(request.POST)

        form.fields["referred_doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        )

        if form.is_valid():
            phone = (form.cleaned_data.get("phone") or "").strip()

            duplicate_patients = Patient.objects.filter(
                customer=customer,
                phone=phone
            )

            if phone and duplicate_patients.exists():
                messages.warning(
                    request,
                    "Warning: This mobile number is already registered. "
                    "You can still register this patient if this is a family member."
                )

            # Patient create
            patient = form.save(commit=False)
            patient.customer = customer
            patient.save()

            # First OPD Visit create
            opd_visit = OPDVisit.objects.create(
                customer=customer,
                patient=patient
            )

            # First OPD Number becomes permanent Patient ID
            patient.patient_code = opd_visit.opd_number
            patient.save(update_fields=["patient_code"])

            messages.success(
                request,
                f"Patient registered successfully. "
                f"Patient ID: {patient.patient_code} | "
                f"OPD Number: {opd_visit.opd_number}"
            )

            # Radiology booking par wapas bhejein
            if safe_next_url:
                return redirect(safe_next_url)

            return redirect("patient_list")

    else:
        form = PatientForm()

        form.fields["referred_doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        )

    return render(
        request,
        "hospital/add_patient.html",
        {
            "form": form,
            "next_url": safe_next_url,
        }
    )



@login_required(login_url="login")
def view_patient(request, patient_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=customer
    )

    return render(request, "hospital/view_patient.html", {
        "patient": patient,
    })

@login_required(login_url="login")
def edit_patient(request, patient_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=customer
    )

    if request.method == "POST":
        form = PatientForm(request.POST, instance=patient)

        form.fields["referred_doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        )

        if form.is_valid():
            admin_password = request.POST.get("admin_password", "")

            if not admin_password:
                messages.error(
                    request,
                    "Please enter Hospital Admin password."
                )

            elif not request.user.check_password(admin_password):
                messages.error(
                    request,
                    "Incorrect Admin Password. Patient details were not updated."
                )

            else:
                form.save()
                messages.success(
                    request,
                    "Patient details updated successfully."
                )
                return redirect("patient_list")

    else:
        form = PatientForm(instance=patient)

        form.fields["referred_doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        )

    return render(
        request,
        "hospital/edit_patient.html",
        {"form": form, "patient": patient}
    )


@login_required(login_url="login")
def delete_patient(request, patient_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=customer
    )

    if request.method == "POST":
        admin_password = request.POST.get("admin_password", "")

        if not admin_password:
            messages.error(
                request,
                "Please enter Hospital Admin password."
            )

        elif not request.user.check_password(admin_password):
            messages.error(
                request,
                "Incorrect Admin Password. Patient was not deleted."
            )

        else:
            patient.is_active = False
            patient.save(update_fields=["is_active"])

            messages.success(
               request,
                    "Patient deactivated successfully. OPD history has been preserved."
                            )

            return redirect("patient_list")
            messages.success(
                request,
                "Patient deleted successfully."
            )
            return redirect("patient_list")

    return render(
        request,
        "hospital/delete_patient.html",
        {"patient": patient}
    )

@login_required(login_url="login")
def add_opd_visit(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":
        form = OPDVisitForm(request.POST)

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        )

        if form.is_valid():
            opd_visit = form.save(commit=False)
            opd_visit.customer = customer

            # Ensure selected patient belongs to this hospital
            if opd_visit.patient.customer_id != customer.id:
                messages.error(request, "Invalid patient selection.")
            else:
                opd_visit.save()

                messages.success(
                    request,
                    f"OPD registered successfully. OPD Number: {opd_visit.opd_number}"
                )

                return redirect("opd_list")

    else:
        form = OPDVisitForm()

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        )

    return render(
        request,
        "hospital/add_opd.html",
        {"form": form}
    )
@login_required(login_url="login")
def opd_detail(request, opd_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    opd = get_object_or_404(
        OPDVisit.objects.select_related(
            "patient",
            "patient__referred_doctor"
        ),
        id=opd_id,
        customer=customer
    )

    print("========== OPD DETAIL DEBUG ==========")
    print("OPD:", opd.opd_number)
    print("PATIENT:", opd.patient)
    print("PATIENT NAME:", opd.patient.patient_name)
    print("PATIENT CODE:", opd.patient.patient_code)
    print("PATIENT PHONE:", opd.patient.phone)
    print("======================================")

    return render(
        request,
        "hospital/opd_detail.html",
        {
            "opd": opd,
            "patient": opd.patient,
        }
    )
@login_required(login_url="login")
def edit_opd_visit(request, opd_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    opd = get_object_or_404(
        OPDVisit.objects.select_related("patient"),
        pk=opd_id,
        customer=customer
    )

    if request.method == "POST":
        form = OPDVisitForm(request.POST, instance=opd)

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer
        )

        if form.is_valid():
            opd_visit = form.save(commit=False)
            opd_visit.customer = customer
            opd_visit.save()

            messages.success(
                request,
                "OPD visit details updated successfully."
            )

            return redirect("opd_detail", opd_id=opd.id)

    else:
        form = OPDVisitForm(instance=opd)

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer
        )

    return render(
        request,
        "hospital/edit_opd.html",
        {
            "form": form,
            "opd": opd,
            "patient": opd.patient,
        }
    )


@login_required(login_url="login")
def opd_list(request):
    from django.db.models import Q
    from django.utils import timezone
    from django.utils.dateparse import parse_date

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    today = timezone.localdate()

    # Summary counts
    total_opd = OPDVisit.objects.filter(
        customer=customer
    ).count()

    today_opd = OPDVisit.objects.filter(
        customer=customer,
        visit_date=today
    ).count()

    # Base OPD Query
    opd_visits = OPDVisit.objects.filter(
        customer=customer
    ).select_related(
        "patient",
        "patient__referred_doctor"
    ).order_by("-created_at")

    # Search
    search = request.GET.get("search", "").strip()

    if search:
        opd_visits = opd_visits.filter(
            Q(opd_number__icontains=search) |
            Q(patient__patient_code__icontains=search) |
            Q(patient__patient_name__icontains=search) |
            Q(patient__phone__icontains=search)
        )

    # Date filters
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()

    start_date = parse_date(from_date) if from_date else None
    end_date = parse_date(to_date) if to_date else None

    if start_date and end_date and start_date > end_date:
        start_date, end_date = end_date, start_date
        from_date = start_date.isoformat()
        to_date = end_date.isoformat()

    if start_date:
        opd_visits = opd_visits.filter(
            visit_date__gte=start_date
        )

    if end_date:
        opd_visits = opd_visits.filter(
            visit_date__lte=end_date
        )

    # Doctor filter
    doctors = Doctor.objects.filter(
    customer=customer,
    is_active=True
    ).order_by("doctor_name")

    doctor_id = request.GET.get("doctor", "").strip()

    if doctor_id.isdigit():
        opd_visits = opd_visits.filter(
            patient__referred_doctor_id=int(doctor_id)
        )
    else:
        doctor_id = ""

    context = {
        "opd_visits": opd_visits,
        "search": search,
        "from_date": from_date,
        "to_date": to_date,
        "doctors": doctors,
        "doctor_id": doctor_id,
        "total_opd": total_opd,
        "today_opd": today_opd,
    }

    return render(
        request,
        "hospital/opd_list.html",
        context
    )

@login_required(login_url="login")
def patient_print_settings(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    print_settings, created = PatientPrintSettings.objects.get_or_create(
        customer=customer
    )

    if request.method == "POST":
        form = PatientPrintSettingsForm(
            request.POST,
            request.FILES,
            instance=print_settings
        )

        if form.is_valid():
            settings = form.save(commit=False)

            if request.POST.get("remove_header") == "yes":
                settings.header_image = None

            if request.POST.get("remove_footer") == "yes":
                settings.footer_image = None

            settings.save()

            messages.success(
                request,
                "Patient print settings saved successfully."
            )

            return redirect("patient_print_settings")

    else:
        form = PatientPrintSettingsForm(instance=print_settings)

    return render(
        request,
        "hospital/patient_print_settings.html",
        {
            "form": form,
            "print_settings": print_settings,
        }
    )
@login_required(login_url="login")
def radiology_print_settings(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    print_settings, created = RadiologyPrintSettings.objects.get_or_create(
        customer=customer
    )

    if request.method == "POST":

        form = RadiologyPrintSettingsForm(
            request.POST,
            request.FILES,
            instance=print_settings
        )

        if form.is_valid():

            settings = form.save(commit=False)
            settings.customer = customer

            # Remove Header
            if request.POST.get("remove_header") == "yes":
                settings.header_image = None

            # Remove Footer
            if request.POST.get("remove_footer") == "yes":
                settings.footer_image = None

            # Remove Radiologist Signature
            if request.POST.get("remove_radiologist_signature") == "yes":
                settings.reporting_radiologist_signature = None

            # Remove Verified By Signature
            if request.POST.get("remove_verified_signature") == "yes":
                settings.verified_by_signature = None

            settings.save()

            messages.success(
                request,
                "Radiology print settings saved successfully."
            )

            return redirect("radiology_print_settings")

    else:
        form = RadiologyPrintSettingsForm(
            instance=print_settings
        )

    return render(
        request,
        "hospital/radiology_print_settings.html",
        {
            "form": form,
            "print_settings": print_settings,
        }
    )
@login_required(login_url="login")
def print_patient_parchi(request, patient_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patient = get_object_or_404(
        Patient,
        id=patient_id,
        customer=customer
    )

    # Patient का सबसे नया OPD Visit
    opd_visit = patient.opd_visits.filter(
        customer=customer
    ).order_by("-visit_date", "-created_at").first()

    # Hospital की Header और Footer Settings
    print_settings = PatientPrintSettings.objects.filter(
        customer=customer
    ).first()

    return render(
        request,
        "hospital/print_patient_parchi.html",
        {
            "patient": patient,
            "opd_visit": opd_visit,
            "print_settings": print_settings,
        }
    )

@login_required(login_url="login")
def hospital_profile(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    profile, created = HospitalProfile.objects.get_or_create(
        customer=customer,
        defaults={
            "hospital_name": customer.customer_name
        }
    )

    if request.method == "POST":
        form = HospitalProfileForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            hospital_profile_data = form.save(commit=False)
            hospital_profile_data.customer = customer
            hospital_profile_data.save()

            messages.success(
                request,
                "Hospital profile updated successfully."
            )

            return redirect("hospital_profile")

    else:
        form = HospitalProfileForm(instance=profile)

    return render(
        request,
        "hospital/hospital_profile.html",
        {
            "form": form,
            "profile": profile,
        }
    )
@login_required(login_url="login")
def hospital_settings(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    return render(request, "hospital/settings.html")


@login_required(login_url="login")
@transaction.atomic
def create_bill(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    BillItemFormSet = formset_factory(
        BillItemForm,
        extra=1,
        can_delete=False
    )

    if request.method == "POST":

        form = BillForm(request.POST)
        item_formset = BillItemFormSet(
            request.POST,
            prefix="items"
        )

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        )

        form.fields["opd_visit"].queryset = OPDVisit.objects.filter(
            customer=customer
        )

        if form.is_valid() and item_formset.is_valid():

            patient = form.cleaned_data["patient"]
            opd_visit = form.cleaned_data.get("opd_visit")
            discount = form.cleaned_data["discount"] or Decimal("0")

            if opd_visit and opd_visit.patient_id != patient.id:
                messages.error(
                    request,
                    "Selected OPD does not belong to this patient."
                )
            else:

                valid_items = [
                    item for item in item_formset.cleaned_data
                    if item and item.get("description")
                ]

                if not valid_items:
                    messages.error(
                        request,
                        "Please enter at least one bill item."
                    )
                else:

                    subtotal = Decimal("0")

                    for item in valid_items:
                        quantity = item["quantity"]
                        unit_price = item["unit_price"]

                        if quantity <= 0 or unit_price < 0:
                            messages.error(
                                request,
                                "Quantity must be positive and price cannot be negative."
                            )
                            return render(
                                request,
                                "hospital/create_bill.html",
                                {
                                    "form": form,
                                    "item_formset": item_formset,
                                }
                            )

                        subtotal += quantity * unit_price

                    if discount < 0 or discount > subtotal:
                        messages.error(
                            request,
                            "Discount cannot be negative or greater than subtotal."
                        )
                    else:

                        bill = form.save(commit=False)
                        bill.customer = customer
                        bill.subtotal = subtotal
                        bill.total_amount = subtotal - discount
                        bill.save()

                        for item in valid_items:
                            BillItem.objects.create(
                                bill=bill,
                                description=item["description"],
                                quantity=item["quantity"],
                                unit_price=item["unit_price"],
                                amount=(
                                    item["quantity"] *
                                    item["unit_price"]
                                )
                            )

                        messages.success(
                            request,
                            "Bill created successfully."
                        )

                        return redirect("create_bill")

        else:
            messages.error(
                request,
                "Please correct the errors in the bill form."
            )

    else:
        form = BillForm()
        item_formset = BillItemFormSet(prefix="items")

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        )

        form.fields["opd_visit"].queryset = OPDVisit.objects.filter(
            customer=customer
        )

    return render(
        request,
        "hospital/create_bill.html",
        {
            "form": form,
            "item_formset": item_formset,
        }
    )


@login_required(login_url="login")
def room_list(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    rooms = Room.objects.filter(
        customer=customer
    ).prefetch_related("beds").order_by("room_number")

    context = {
        "rooms": rooms,
        "total_rooms": rooms.count(),
        "active_rooms": rooms.filter(is_active=True).count(),
        "total_beds": Bed.objects.filter(
            customer=customer
        ).count(),
    }

    return render(
        request,
        "hospital/room_list.html",
        context
    )

@login_required(login_url="login")
def add_room(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":

        form = RoomForm(request.POST)

        if form.is_valid():

            room = form.save(commit=False)
            room.customer = customer
            room.save()

            messages.success(
                request,
                "Room added successfully."
            )

            return redirect("room_list")

    else:
        form = RoomForm()

    return render(
        request,
        "hospital/add_room.html",
        {"form": form}
    )

@login_required(login_url="login")
def bed_list(request):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    beds = Bed.objects.filter(
        customer=customer
    ).select_related("room").order_by("room__room_number", "bed_number")

    context = {
        "beds": beds,
        "total_beds": beds.count(),
        "active_beds": beds.filter(is_active=True).count(),
        "occupied_beds": sum(1 for bed in beds if bed.is_occupied),
    }
    return render(request, "hospital/bed_list.html", context)


@login_required(login_url="login")
def add_bed(request):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":
        form = BedForm(request.POST)
        form.fields["room"].queryset = Room.objects.filter(
            customer=customer,
            is_active=True
        )

        if form.is_valid():
            bed = form.save(commit=False)
            bed.customer = customer
            bed.save()
            messages.success(request, "Bed added successfully.")
            return redirect("bed_list")
    else:
        form = BedForm()
        form.fields["room"].queryset = Room.objects.filter(
            customer=customer,
            is_active=True
        )

    return render(request, "hospital/add_bed.html", {"form": form})
@login_required(login_url="login")
def modify_bed(request, bed_id):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    bed = get_object_or_404(
        Bed,
        id=bed_id,
        customer=customer
    )

    if request.method == "POST":
        form = BedForm(request.POST, instance=bed)
    else:
        form = BedForm(instance=bed)

    form.fields["room"].queryset = Room.objects.filter(
        customer=customer,
        is_active=True
    )

    if request.method == "POST" and form.is_valid():
        new_room = form.cleaned_data["room"]
        new_bed_number = form.cleaned_data["bed_number"]
        new_is_active = form.cleaned_data.get("is_active", bed.is_active)

        if bed.is_occupied and (
            new_room != bed.room or
            new_bed_number != bed.bed_number or
            not new_is_active
        ):
            form.add_error(
                None,
                "This bed is occupied. Room, bed number and active status cannot be changed until the patient is discharged."
            )
        else:
            updated_bed = form.save(commit=False)
            updated_bed.customer = customer
            updated_bed.save()

            messages.success(request, "Bed details updated successfully.")
            return redirect("bed_list")

    return render(
        request,
        "hospital/modify_bed.html",
        {
            "form": form,
            "bed": bed
        }
    )

@login_required(login_url="login")
def add_ipd_admission(request):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":
        form = IPDAdmissionForm(request.POST)
    else:
        form = IPDAdmissionForm()

    # केवल इसी अस्पताल के records दिखाएँ
    form.fields["patient"].queryset = Patient.objects.filter(
        customer=customer,
        is_active=True
    )

    form.fields["doctor"].queryset = Doctor.objects.filter(
        customer=customer,
        is_active=True
    )

    form.fields["bed"].queryset = Bed.objects.filter(
        customer=customer,
        is_active=True,
        room__is_active=True
    ).select_related("room")

    if request.method == "POST" and form.is_valid():
        bed = form.cleaned_data["bed"]
        patient = form.cleaned_data["patient"]

        if bed.is_occupied:
            form.add_error("bed", "This bed is already occupied.")
        elif IPDAdmission.objects.filter(
            customer=customer,
            patient=patient,
            status="Admitted"
        ).exists():
            form.add_error("patient", "This patient is already admitted.")
        else:
            try:
                with transaction.atomic():
                    admission = form.save(commit=False)
                    admission.customer = customer
                    admission.status = "Admitted"
                    admission.save()

                messages.success(
                    request,
                    "Patient admitted successfully."
                )
                return redirect("ipd_admission_list")

            except IntegrityError:
                form.add_error(
                    None,
                    "This bed or patient has already been admitted. Please refresh and try again."
                )

    return render(
        request,
        "hospital/add_ipd_admission.html",
        {"form": form}
    )
@login_required(login_url="login")
def ipd_admission_detail(request, admission_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    admission = get_object_or_404(
        IPDAdmission.objects.select_related(
            "patient",
            "doctor",
            "bed",
            "bed__room"
        ),
        id=admission_id,
        customer=customer
    )

    context = {
        "admission": admission,
    }

    return render(
        request,
        "hospital/ipd_admission_detail.html",
        context
    )
@login_required(login_url="login")
def ipd_admission_list(request):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    admissions = IPDAdmission.objects.filter(
        customer=customer
    ).select_related(
        "patient", "doctor", "bed", "bed__room"
    ).order_by("-admission_date", "-id")

    search = request.GET.get("search", "").strip()
    status = request.GET.get("status", "").strip()

    if search:
        admissions = admissions.filter(
            Q(admission_number__icontains=search) |
            Q(patient__patient_name__icontains=search) |
            Q(patient__patient_code__icontains=search) |
            Q(bed__room__room_number__icontains=search) |
            Q(bed__bed_number__icontains=search)
        )

    if status in ["Admitted", "Discharged"]:
        admissions = admissions.filter(status=status)

    context = {
        "admissions": admissions,
        "total_admissions": IPDAdmission.objects.filter(
            customer=customer
        ).count(),
        "admitted_count": IPDAdmission.objects.filter(
            customer=customer, status="Admitted"
        ).count(),
        "discharged_count": IPDAdmission.objects.filter(
            customer=customer, status="Discharged"
        ).count(),
        "search": search,
        "selected_status": status,
    }

    return render(
        request,
        "hospital/ipd_admission_list.html",
        context
    )



@login_required(login_url="login")
def ipd_dashboard(request):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    beds = Bed.objects.filter(customer=customer)

    admissions = IPDAdmission.objects.filter(
        customer=customer
    )

    context = {
        "total_beds": beds.count(),
        "total_admissions": admissions.count(),
        "admitted_count": admissions.filter(status="Admitted").count(),
        "discharged_count": admissions.filter(status="Discharged").count(),
    }

    return render(
        request,
        "hospital/ipd_dashboard.html",
        context
    )

@login_required(login_url="login")
def edit_room(request, room_id):
    customer = get_hospital_customer(request)

    room = get_object_or_404(
        Room,
        id=room_id,
        customer=customer
    )

    if request.method == "POST":
        form = RoomForm(request.POST, instance=room)

        if form.is_valid():
            form.save()
            messages.success(request, "Room updated successfully.")
            return redirect("ipd_dashboard")
    else:
        form = RoomForm(instance=room)

    return render(
        request,
        "hospital/edit_room.html",
        {"form": form, "room": room}
    )
@login_required(login_url="login")
def edit_ipd_admission(request, admission_id):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    admission = get_object_or_404(
        IPDAdmission,
        id=admission_id,
        customer=customer
    )

    if request.method == "POST":
        form = IPDAdmissionForm(request.POST, instance=admission)
    else:
        form = IPDAdmissionForm(instance=admission)

    # केवल इसी हॉस्पिटल के Patient दिखाएँ
    form.fields["patient"].queryset = Patient.objects.filter(
        customer=customer,
        is_active=True
    ).filter(
        Q(pk=admission.patient_id) | Q(is_active=True)
    )

    # केवल इसी हॉस्पिटल के Doctor दिखाएँ
    form.fields["doctor"].queryset = Doctor.objects.filter(
        customer=customer,
        is_active=True
    )

    # वर्तमान Bed और उपलब्ध Beds दिखाएँ
    form.fields["bed"].queryset = Bed.objects.filter(
        customer=customer
    ).filter(
        Q(pk=admission.bed_id) |
        Q(is_active=True, room__is_active=True)
    ).select_related("room")

    if request.method == "POST" and form.is_valid():
        selected_bed = form.cleaned_data["bed"]
        selected_patient = form.cleaned_data["patient"]

        # जाँचें कि Bed किसी दूसरे admitted patient के पास तो नहीं है
        bed_is_occupied = IPDAdmission.objects.filter(
            customer=customer,
            bed=selected_bed,
            status="Admitted"
        ).exclude(
            pk=admission.pk
        ).exists()

        # जाँचें कि Patient पहले से किसी दूसरे Admission में तो नहीं है
        patient_already_admitted = IPDAdmission.objects.filter(
            customer=customer,
            patient=selected_patient,
            status="Admitted"
        ).exclude(
            pk=admission.pk
        ).exists()

        if bed_is_occupied:
            form.add_error("bed", "This bed is already occupied.")
        elif patient_already_admitted:
            form.add_error("patient", "This patient is already admitted.")
        else:
            updated_admission = form.save(commit=False)
            updated_admission.customer = customer
            updated_admission.save()

            messages.success(request, "IPD Admission updated successfully.")
            return redirect(
                "ipd_admission_detail",
                admission_id=admission.id
            )

    return render(
        request,
        "hospital/edit_ipd_admission.html",
        {
            "form": form,
            "admission": admission
        }
    )


@login_required(login_url="login")
def delete_ipd_admission(request, admission_id):
    customer = get_hospital_customer(request)
    if customer is None:
        return redirect("account_inactive")

    admission = get_object_or_404(
        IPDAdmission,
        id=admission_id,
        customer=customer
    )

    if request.method == "POST":
        admission.delete()
        messages.success(request, "IPD Admission deleted successfully.")
        return redirect("ipd_admission_list")

    return render(
        request,
        "hospital/confirm_delete_ipd_admission.html",
        {"admission": admission}
    )
@login_required(login_url="login")
def discharge_ipd_admission(request, admission_id):
    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    admission = get_object_or_404(
        IPDAdmission,
        id=admission_id,
        customer=customer
    )

    if admission.status == "Discharged":
        messages.warning(request, "This patient is already discharged.")
        return redirect(
            "ipd_admission_detail",
            admission_id=admission.id
        )

    if request.method == "POST":
        form = IPDDischargeForm(request.POST, instance=admission)
    else:
        form = IPDDischargeForm(instance=admission)

    form.fields["discharge_date"].required = True

    if request.method == "POST" and form.is_valid():
        admission = form.save(commit=False)
        admission.status = "Discharged"
        admission.customer = customer
        admission.save()

        messages.success(
            request,
            "Patient discharged successfully. Bed is now available."
        )

        return redirect(
            "ipd_admission_detail",
            admission_id=admission.id
        )

    return render(
        request,
        "hospital/discharge_ipd_admission.html",
        {
            "form": form,
            "admission": admission
        }
    )

@login_required(login_url="login")
def ipd_bed_transfer(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    admissions = IPDAdmission.objects.filter(
        customer=customer,
        status="Admitted"
    ).select_related(
        "patient", "bed", "bed__room", "doctor"
    ).order_by("-admission_date")

    admission_id = request.GET.get("admission", "").strip()
    selected_admission = None
    form = IPDBedTransferForm()

    if admission_id.isdigit():
        selected_admission = get_object_or_404(
            IPDAdmission.objects.select_related(
                "patient", "bed", "bed__room"
            ),
            pk=int(admission_id),
            customer=customer,
            status="Admitted"
        )

    if selected_admission:
        available_beds = Bed.objects.filter(
            customer=customer,
            is_active=True,
            room__is_active=True
        ).exclude(
            pk=selected_admission.bed_id
        ).exclude(
            ipd_admissions__customer=customer,
            ipd_admissions__status="Admitted"
        ).select_related("room").distinct()

        form.fields["new_bed"].queryset = available_beds

    if request.method == "POST":

        admission_id = request.POST.get("admission_id", "").strip()

        if not admission_id.isdigit():
            messages.error(request, "Please select a valid admission.")
            return redirect("ipd_bed_transfer")

        form = IPDBedTransferForm(request.POST)

        try:
            with transaction.atomic():

                admission = get_object_or_404(
                    IPDAdmission.objects.select_for_update(),
                    pk=int(admission_id),
                    customer=customer,
                    status="Admitted"
                )

                available_beds = Bed.objects.filter(
                    customer=customer,
                    is_active=True,
                    room__is_active=True
                ).exclude(
                    pk=admission.bed_id
                ).exclude(
                    ipd_admissions__customer=customer,
                    ipd_admissions__status="Admitted"
                ).select_related("room").distinct()

                form.fields["new_bed"].queryset = available_beds

                if form.is_valid():

                    new_bed = form.cleaned_data["new_bed"]

                    new_bed = Bed.objects.select_for_update().get(
                        pk=new_bed.pk,
                        customer=customer
                    )

                    old_bed = admission.bed

                    if new_bed.pk == old_bed.pk:
                        form.add_error(
                            "new_bed",
                            "Please select a different bed."
                        )

                    elif not new_bed.is_active or not new_bed.room.is_active:
                        form.add_error(
                            "new_bed",
                            "Selected bed or room is inactive."
                        )

                    elif IPDAdmission.objects.filter(
                        customer=customer,
                        bed=new_bed,
                        status="Admitted"
                    ).exists():
                        form.add_error(
                            "new_bed",
                            "This bed has already been occupied."
                        )

                    else:
                        IPDBedTransfer.objects.create(
                            customer=customer,
                            admission=admission,
                            old_bed=old_bed,
                            new_bed=new_bed,
                            transfer_date=form.cleaned_data["transfer_date"],
                            reason=form.cleaned_data["reason"],
                            transferred_by=request.user
                        )

                        admission.bed = new_bed
                        admission.save(update_fields=["bed"])

                        messages.success(
                            request,
                            "Patient bed transferred successfully."
                        )

                        return redirect(
                            "ipd_admission_detail",
                            admission_id=admission.id
                        )

        except IntegrityError:
            messages.error(
                request,
                "The selected bed is no longer available. Please refresh and try again."
            )

        selected_admission = get_object_or_404(
            IPDAdmission.objects.select_related(
                "patient", "bed", "bed__room"
            ),
            pk=int(admission_id),
            customer=customer,
            status="Admitted"
        )

    return render(
        request,
        "hospital/ipd_bed_transfer.html",
        {
            "admissions": admissions,
            "selected_admission": selected_admission,
            "form": form,
        }
    )


@login_required(login_url="login")
def ipd_transfer_history(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    transfers = IPDBedTransfer.objects.filter(
        customer=customer
    ).select_related(
        "admission",
        "admission__patient",
        "old_bed",
        "old_bed__room",
        "new_bed",
        "new_bed__room",
        "transferred_by"
    ).order_by("-transfer_date")

    search = request.GET.get("search", "").strip()

    if search:
        transfers = transfers.filter(
            Q(admission__admission_number__icontains=search) |
            Q(admission__patient__patient_name__icontains=search) |
            Q(admission__patient__patient_code__icontains=search) |
            Q(old_bed__room__room_number__icontains=search) |
            Q(new_bed__room__room_number__icontains=search)
        )

    return render(
        request,
        "hospital/ipd_transfer_history.html",
        {
            "transfers": transfers,
            "search": search,
        }
    )


@login_required(login_url="login")
def ipd_patient_history(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patients = Patient.objects.filter(
        customer=customer
    ).annotate(
        total_ipd_admissions=models.Count("ipd_admissions")
    ).order_by("patient_name")

    search = request.GET.get("search", "").strip()

    if search:
        patients = patients.filter(
            Q(patient_name__icontains=search) |
            Q(patient_code__icontains=search) |
            Q(phone__icontains=search)
        )

    return render(
        request,
        "hospital/ipd_patient_history.html",
        {
            "patients": patients,
            "search": search,
        }
    )


@login_required(login_url="login")
def ipd_patient_history_detail(request, patient_id):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    patient = get_object_or_404(
        Patient,
        pk=patient_id,
        customer=customer
    )

    admissions = IPDAdmission.objects.filter(
        customer=customer,
        patient=patient
    ).select_related(
        "doctor",
        "bed",
        "bed__room"
    ).prefetch_related(
        "bed_transfers__old_bed__room",
        "bed_transfers__new_bed__room",
        "bed_transfers__transferred_by"
    ).order_by("-admission_date")

    return render(
        request,
        "hospital/ipd_patient_history_detail.html",
        {
            "patient": patient,
            "admissions": admissions,
        }
    )
# ==========================================
# APPOINTMENT MANAGEMENT
# ==========================================

@login_required(login_url="login")
def appointment_list(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    appointments = Appointment.objects.filter(
        customer=customer
    ).select_related(
        "patient",
        "doctor"
    ).order_by(
        "-appointment_date",
        "-appointment_time"
    )

    search = request.GET.get("search", "").strip()
    selected_date = request.GET.get("date", "").strip()
    selected_doctor = request.GET.get("doctor", "").strip()
    selected_status = request.GET.get("status", "").strip()

    if search:
        appointments = appointments.filter(
            Q(appointment_number__icontains=search)
            | Q(patient__patient_name__icontains=search)
            | Q(patient__phone__icontains=search)
            | Q(doctor__doctor_name__icontains=search)
        )

    if selected_date:
        parsed_date = parse_date(selected_date)

        if parsed_date:
            appointments = appointments.filter(
                appointment_date=parsed_date
            )

    if selected_doctor.isdigit():
        appointments = appointments.filter(
            doctor_id=int(selected_doctor)
        )

    if selected_status:
        appointments = appointments.filter(
            status=selected_status
        )

    doctors = Doctor.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("doctor_name")

    today = timezone.localdate()

    today_count = Appointment.objects.filter(
        customer=customer,
        appointment_date=today
    ).exclude(status="CANCELLED").count()

    pending_count = Appointment.objects.filter(
        customer=customer,
        status="PENDING"
    ).count()

    confirmed_count = Appointment.objects.filter(
        customer=customer,
        status="CONFIRMED"
    ).count()

    context = {
        "appointments": appointments,
        "doctors": doctors,
        "search": search,
        "selected_date": selected_date,
        "selected_doctor": selected_doctor,
        "selected_status": selected_status,
        "today_count": today_count,
        "pending_count": pending_count,
        "confirmed_count": confirmed_count,
    }

    return render(
        request,
        "hospital/appointment_list.html",
        context
    )


@login_required(login_url="login")
def doctor_appointment_schedule(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    today = timezone.localdate()

    selected_date = request.GET.get("date", "").strip()
    selected_doctor = request.GET.get("doctor", "").strip()
    view_mode = request.GET.get("view", "daily").strip().lower()

    if view_mode not in ["daily", "weekly"]:
        view_mode = "daily"

    schedule_date = parse_date(selected_date) if selected_date else today

    if schedule_date is None:
        schedule_date = today

    appointments = Appointment.objects.filter(
        customer=customer
    ).select_related(
        "patient",
        "doctor"
    ).exclude(
        status="CANCELLED"
    )

    if selected_doctor.isdigit():
        appointments = appointments.filter(
            doctor_id=int(selected_doctor)
        )
    else:
        selected_doctor = ""

    if view_mode == "daily":

        appointments = appointments.filter(
            appointment_date=schedule_date
        )

        period_start = schedule_date
        period_end = schedule_date

    else:

        period_start = schedule_date - timezone.timedelta(
            days=schedule_date.weekday()
        )

        period_end = period_start + timezone.timedelta(days=6)

        appointments = appointments.filter(
            appointment_date__range=[
                period_start,
                period_end
            ]
        )

    appointments = appointments.order_by(
        "doctor__doctor_name",
        "appointment_date",
        "appointment_time"
    )

    doctors = Doctor.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("doctor_name")

    schedule_by_doctor = {}

    for appointment in appointments:

        doctor_id = appointment.doctor_id

        if doctor_id not in schedule_by_doctor:

            schedule_by_doctor[doctor_id] = {
                "doctor": appointment.doctor,
                "appointments": [],
                "total": 0,
                "pending": 0,
                "confirmed": 0,
                "completed": 0,
                "no_show": 0,
            }

        doctor_data = schedule_by_doctor[doctor_id]

        doctor_data["appointments"].append(appointment)

        doctor_data["total"] += 1

        if appointment.status == "PENDING":
            doctor_data["pending"] += 1

        elif appointment.status == "CONFIRMED":
            doctor_data["confirmed"] += 1

        elif appointment.status == "COMPLETED":
            doctor_data["completed"] += 1

        elif appointment.status == "NO_SHOW":
            doctor_data["no_show"] += 1

    context = {
        "appointments": appointments,
        "doctors": doctors,
        "selected_date": schedule_date,
        "selected_doctor": selected_doctor,
        "view_mode": view_mode,
        "period_start": period_start,
        "period_end": period_end,
        "schedule_by_doctor": schedule_by_doctor,
    }

    return render(
        request,
        "hospital/doctor_appointment_schedule.html",
        context
    )


@login_required(login_url="login")
def add_appointment(request):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    if request.method == "POST":
        form = AppointmentForm(request.POST)

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        ).order_by("patient_name")

        form.fields["doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        ).order_by("doctor_name")

        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.customer = customer

            try:
                appointment.full_clean()
                appointment.save()

                messages.success(
                    request,
                    f"Appointment {appointment.appointment_number} created successfully."
                )

                return redirect(
                    "appointment_detail",
                    appointment_id=appointment.pk
                )

            except ValidationError as e:
                if hasattr(e, "message_dict"):
                    for field_errors in e.message_dict.values():
                        for error in field_errors:
                            messages.error(request, error)
                else:
                    for error in e.messages:
                        messages.error(request, error)

    else:
        form = AppointmentForm(initial={
            "appointment_date": timezone.localdate(),
            "duration_minutes": 15,
            "status": "PENDING",
        })

        form.fields["patient"].queryset = Patient.objects.filter(
            customer=customer,
            is_active=True
        ).order_by("patient_name")

        form.fields["doctor"].queryset = Doctor.objects.filter(
            customer=customer,
            is_active=True
        ).order_by("doctor_name")

    return render(
        request,
        "hospital/appointment_form.html",
        {
            "form": form,
            "page_title": "Book Appointment",
        }
    )


@login_required(login_url="login")
def edit_appointment(request, appointment_id):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    appointment = get_object_or_404(
        Appointment,
        pk=appointment_id,
        customer=customer
    )

    if appointment.status in ["CANCELLED", "COMPLETED"]:
        messages.warning(
            request,
            "Cancelled or completed appointments cannot be edited."
        )
        return redirect(
            "appointment_detail",
            appointment_id=appointment.pk
        )

    if request.method == "POST":
        form = AppointmentForm(
            request.POST,
            instance=appointment
        )
    else:
        form = AppointmentForm(instance=appointment)

    form.fields["patient"].queryset = Patient.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("patient_name")

    form.fields["doctor"].queryset = Doctor.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("doctor_name")

    if request.method == "POST" and form.is_valid():
        updated_appointment = form.save(commit=False)
        updated_appointment.customer = customer

        try:
            updated_appointment.full_clean()
            updated_appointment.save()

            messages.success(
                request,
                "Appointment updated successfully."
            )

            return redirect(
                "appointment_detail",
                appointment_id=appointment.pk
            )

        except ValidationError as e:
            if hasattr(e, "message_dict"):
                for field_errors in e.message_dict.values():
                    for error in field_errors:
                        messages.error(request, error)
            else:
                for error in e.messages:
                    messages.error(request, error)

    return render(
        request,
        "hospital/appointment_form.html",
        {
            "form": form,
            "page_title": "Edit Appointment",
            "appointment": appointment,
        }
    )


@login_required(login_url="login")
def appointment_detail(request, appointment_id):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    appointment = get_object_or_404(
        Appointment.objects.select_related(
            "patient",
            "doctor"
        ),
        pk=appointment_id,
        customer=customer
    )

    return render(
        request,
        "hospital/appointment_detail.html",
        {
            "appointment": appointment
        }
    )


@login_required(login_url="login")
def cancel_appointment(request, appointment_id):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    appointment = get_object_or_404(
        Appointment,
        pk=appointment_id,
        customer=customer
    )

    if request.method == "POST":

        if appointment.status in ["COMPLETED", "CANCELLED"]:
            messages.warning(
                request,
                "This appointment cannot be cancelled."
            )
        else:
            appointment.status = "CANCELLED"
            appointment.save(update_fields=[
                "status",
                "updated_at"
            ])

            messages.success(
                request,
                "Appointment cancelled successfully."
            )

    return redirect(
        "appointment_detail",
        appointment_id=appointment.pk
    )


@login_required(login_url="login")
def print_appointment(request, appointment_id):

    customer = get_hospital_customer(request)

    if customer is None:
        return redirect("account_inactive")

    appointment = get_object_or_404(
        Appointment.objects.select_related(
            "patient",
            "doctor"
        ),
        pk=appointment_id,
        customer=customer
    )

    hospital = HospitalProfile.objects.filter(
        customer=customer
    ).first()

    return render(
        request,
        "hospital/appointment_print.html",
        {
            "appointment": appointment,
            "hospital": hospital,
        }
    )