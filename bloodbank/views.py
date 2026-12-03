

from datetime import date
from django.utils import timezone
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import ValidationError
from .models import (
    Donor,
    BloodCollection,
    BloodScreening,
    BloodIssue,
    BloodTransaction,
)
from .forms import (
    DonorRegistrationForm,
    DonorUpdateForm,
    BloodCollectionForm,
    BloodScreeningForm,
    BloodIssueForm,
    StockReportFilterForm,
    TransactionHistoryFilterForm,
)


# =====================================================
# BLOOD BANK DASHBOARD
# =====================================================


@login_required
def dashboard(request):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    today = timezone.localdate()

    # Only current hospital donors
    total_donors = Donor.objects.filter(
        customer=customer
    ).count()

    # Only current hospital blood collections
    collections = BloodCollection.objects.filter(
        customer=customer
    )

    total_collections = collections.count()

    # Available and non-expired blood units
    available_units = collections.filter(
        status="Available",
        expiry_date__gte=today
    ).count()

    # Units waiting for screening approval
    quarantine_units = collections.filter(
        status="Quarantine"
    ).count()

    # Issued blood units
    issued_units = collections.filter(
        status="Issued"
    ).count()

    # Units whose expiry date has passed
    expired_units = collections.filter(
        expiry_date__lt=today
    ).count()

    context = {
        "total_donors": total_donors,
        "total_collections": total_collections,
        "available_units": available_units,
        "quarantine_units": quarantine_units,
        "issued_units": issued_units,
        "expired_units": expired_units,
    }

    return render(
        request,
        "bloodbank/dashboard.html",
        context
    )



# =====================================================
# DONOR REGISTRATION
# =====================================================

@login_required
def donor_registration(request):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    if request.method == "POST":

        form = DonorRegistrationForm(request.POST)

        if form.is_valid():

            donor = form.save(commit=False)

            donor.customer = customer
            donor.created_by = request.user

            donor.save()

            messages.success(
                request,
                f"Donor registered successfully. Donor Code: {donor.donor_code}"
            )

            return redirect(
                "bloodbank:donor_application_print",
                donor_id=donor.id
            )

        else:

            print("DONOR FORM ERRORS:", form.errors)
            print("DONOR NON FIELD ERRORS:", form.non_field_errors())

            messages.error(
                request,
                "Please correct the errors in the form."
            )

    else:
        form = DonorRegistrationForm()

    return render(
        request,
        "bloodbank/donor_registration.html",
        {"form": form}
    )


# =====================================================
# DONOR APPLICATION PRINT
# =====================================================

@login_required
def donor_application_print(request, donor_id):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(
            request,
            "Hospital account is not linked."
        )
        return redirect("/hospital/")

    donor = get_object_or_404(
        Donor,
        id=donor_id,
        customer=customer
    )

    age = None

    if donor.date_of_birth:

        today = date.today()

        age = today.year - donor.date_of_birth.year

        if (today.month, today.day) < (
            donor.date_of_birth.month,
            donor.date_of_birth.day
        ):
            age -= 1

    return render(
        request,
        "bloodbank/donor_application_print.html",
        {
            "donor": donor,
            "age": age,
        }
    )


# =====================================================
# DONOR LIST MANAGEMENT
# =====================================================

@login_required
def donor_list(request):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    # Only logged-in hospital donors
    donors = Donor.objects.filter(
        customer=customer
    ).order_by("-registration_date", "-id")

    # SEARCH
    search = request.GET.get("search", "").strip()

    if search:

        donors = donors.filter(
            Q(donor_code__icontains=search) |
            Q(donor_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(guardian_name__icontains=search)
        )

    # BLOOD GROUP FILTER
    blood_group = request.GET.get("blood_group", "").strip()

    if blood_group:
        donors = donors.filter(
            blood_group=blood_group
        )

    # REGISTRATION DATE FILTER
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()

    if from_date:
        donors = donors.filter(
            registration_date__gte=from_date
        )

    if to_date:
        donors = donors.filter(
            registration_date__lte=to_date
        )

    # ACTIVE / INACTIVE FILTER
    status = request.GET.get("status", "").strip()

    # Supports either model field name: active or is_active
    donor_status_field = None

    for field_name in ("is_active", "active"):
        try:
            Donor._meta.get_field(field_name)
            donor_status_field = field_name
            break
        except Exception:
            continue

    if donor_status_field:

        if status == "active":
            donors = donors.filter(
                **{donor_status_field: True}
            )

        elif status == "inactive":
            donors = donors.filter(
                **{donor_status_field: False}
            )

    # PAGINATION
    paginator = Paginator(donors, 25)

    page_number = request.GET.get("page")

    page_obj = paginator.get_page(page_number)

    context = {
    "page_obj": page_obj,
    "donors": page_obj.object_list,
    "search": search,
    "blood_group": blood_group,
    "from_date": from_date,
    "to_date": to_date,
    "status": status,
    "blood_groups": [
        "A+", "A-", "B+", "B-",
        "AB+", "AB-", "O+", "O-"
    ],
    "total_donors": paginator.count,
}

    return render(
        request,
        "bloodbank/donor_list.html",
        context
    )


# =====================================================
# DONOR DETAILS
# =====================================================

@login_required
def donor_detail(request, donor_id):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    donor = get_object_or_404(
        Donor,
        id=donor_id,
        customer=customer
    )

    return render(
        request,
        "bloodbank/donor_detail.html",
        {
            "donor": donor
        }
    )


# =====================================================
# DONOR UPDATE
# =====================================================

@login_required
def donor_update(request, donor_id):

    customer = getattr(request.user, "customer", None)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    donor = get_object_or_404(
        Donor,
        id=donor_id,
        customer=customer
    )

    if request.method == "POST":

        form = DonorUpdateForm(
            request.POST,
            instance=donor
        )

        if form.is_valid():

            updated_donor = form.save(commit=False)

            # Preserve hospital ownership
            updated_donor.customer = customer

            # Donor code is not changed here
            updated_donor.save()

            messages.success(
                request,
                "Donor details updated successfully."
            )

            return redirect(
                "bloodbank:donor_detail",
                donor_id=donor.id
            )

        else:

            messages.error(
                request,
                "Please correct the errors in the form."
            )

    else:

        form = DonorUpdateForm(
            instance=donor
        )

    return render(
        request,
        "bloodbank/donor_update.html",
        {
            "form": form,
            "donor": donor,
        }
    )

@login_required
def donor_delete(request, donor_id):
    customer = getattr(request.user, "customer", None)

    if request.method != "POST" or customer is None:
        return redirect("bloodbank:donor_list")

    donor = get_object_or_404(
        Donor, id=donor_id, customer=customer
    )

    password = request.POST.get("password", "")

    if request.user.role != "customer":
        messages.error(request, "Permission denied.")
    elif not request.user.check_password(password):
        messages.error(request, "Incorrect admin password.")
    else:
        donor.delete()
        messages.success(request, "Donor deleted successfully.")

    return redirect("bloodbank:donor_list")

# =====================================================
# COMMON CUSTOMER CHECK
# =====================================================

def get_bloodbank_customer(request):
    return getattr(request.user, "customer", None)


# =====================================================
# BLOOD COLLECTION
# =====================================================

@login_required
def blood_collection(request):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    if request.method == "POST":
        form = BloodCollectionForm(request.POST, customer=customer)

        if form.is_valid():
            collection = form.save(commit=False)
            collection.customer = customer
            collection.collected_by = request.user
            collection.status = "Quarantine"
            collection.save()

            BloodTransaction.objects.create(
                customer=customer,
                collection=collection,
                transaction_type="Collection",
                quantity_ml=collection.volume_ml,
                created_by=request.user,
                details="Blood collected. Unit placed in quarantine pending screening."
            )

            messages.success(
                request,
                f"Collection saved. Bag No: {collection.bag_no}. Unit is in Quarantine."
            )
            return redirect("bloodbank:blood_stock")
    else:
        form = BloodCollectionForm(customer=customer)

    return render(request, "bloodbank/blood_collection.html", {
        "form": form,
    })


# =====================================================
# BLOOD STOCK
# =====================================================

@login_required
def blood_stock(request):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    today = timezone.localdate()

    units = BloodCollection.objects.filter(
        customer=customer
    ).select_related("donor").order_by("-collection_date", "-id")

    available_units = units.filter(
        status="Available",
        expiry_date__gte=today
    )

    expired_units = units.filter(
        expiry_date__lt=today
    )

    return render(request, "bloodbank/blood_stock.html", {
        "units": units,
        "today": today,
        "available_units": available_units,
        "expired_units": expired_units,
        "total_units": units.count(),
        "available_count": available_units.count(),
        "quarantine_count": units.filter(status="Quarantine").count(),
        "rejected_count": units.filter(status="Rejected").count(),
        "expired_count": expired_units.count(),
        "issued_count": units.filter(status="Issued").count(),
    })


# =====================================================
# SCREENING ENTRY AND APPROVAL
# =====================================================

@login_required
def blood_screening(request, collection_id):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    collection = get_object_or_404(
        BloodCollection,
        id=collection_id,
        customer=customer
    )

    screening = BloodScreening.objects.filter(
        collection=collection,
        customer=customer
    ).first()

    if request.method == "POST":
        form = BloodScreeningForm(
            request.POST,
            instance=screening,
            customer=customer
        )

        if form.is_valid():
            record = form.save(commit=False)
            record.customer = customer
            record.collection = collection

            action = request.POST.get("action", "save")

            if action == "approve":
                if not request.user.has_perm("bloodbank.change_bloodscreening"):
                    messages.error(request, "You do not have screening approval permission.")
                    return redirect("bloodbank:blood_screening", collection_id=collection.id)

                record.approved = True
                record.approved_by = request.user
                record.approved_at = timezone.now()

                try:
                    record.full_clean()
                except Exception as exc:
                    form.add_error(None, str(exc))
                else:
                    if collection.expiry_date < timezone.localdate():
                        form.add_error(None, "Expired unit cannot be approved for stock.")
                    else:
                        record.save()
                        collection.status = "Available"
                        collection.save(update_fields=["status"])

                        BloodTransaction.objects.create(
                            customer=customer,
                            collection=collection,
                            transaction_type="Screening Approval",
                            created_by=request.user,
                            details="Screening approved by authorized user. Unit moved to Available stock."
                        )

                        messages.success(request, "Screening approved. Unit moved to Available stock.")
                        return redirect("bloodbank:blood_stock")

            else:
                record.approved = False
                record.approved_by = None
                record.approved_at = None
                record.save()

                if collection.status == "Available":
                    collection.status = "Quarantine"
                    collection.save(update_fields=["status"])

                messages.success(request, "Screening results saved. Unit remains in Quarantine.")
                return redirect("bloodbank:blood_stock")
    else:
        form = BloodScreeningForm(
            instance=screening,
            customer=customer
        )

    return render(request, "bloodbank/blood_screening.html", {
        "form": form,
        "collection": collection,
        "screening": screening,
        "can_approve": request.user.has_perm("bloodbank.change_bloodscreening"),
    })


# =====================================================
# ISSUE BLOOD
# =====================================================

@login_required
def issue_blood(request):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    if not request.user.has_perm("bloodbank.add_bloodissue"):
        messages.error(request, "You do not have permission to issue blood.")
        return redirect("bloodbank:blood_stock")

    if request.method == "POST":
        form = BloodIssueForm(request.POST, customer=customer)

        if form.is_valid():
            try:
                with transaction.atomic():
                    collection = BloodCollection.objects.select_for_update().get(
                        id=form.cleaned_data["collection"].id,
                        customer=customer
                    )

                    if collection.status != "Available":
                        raise ValueError("This unit is not available.")

                    if collection.expiry_date < timezone.localdate():
                        raise ValueError("Expired blood unit cannot be issued.")

                    screening = BloodScreening.objects.filter(
                        collection=collection,
                        customer=customer,
                        approved=True
                    ).first()

                    if not screening:
                        raise ValueError("Approved screening is required.")

                    issue = BloodIssue(
                        customer=customer,
                        collection=collection,
                        issue_date=form.cleaned_data["issue_date"],
                        patient_name=form.cleaned_data["patient_name"],
                        patient_id=form.cleaned_data["patient_id"],
                        hospital_ward=form.cleaned_data["hospital_ward"],
                        crossmatch_status=form.cleaned_data["crossmatch_status"],
                        crossmatch_by=request.user,
                        issued_by=request.user,
                        remarks=form.cleaned_data["remarks"],
                    )

                    issue.full_clean()
                    issue.save()

                    collection.status = "Issued"
                    collection.save(update_fields=["status"])

                    BloodTransaction.objects.create(
                        customer=customer,
                        collection=collection,
                        transaction_type="Blood Issue",
                        quantity_ml=collection.volume_ml,
                        created_by=request.user,
                        details=f"Issued to {issue.patient_name}. Crossmatch: {issue.crossmatch_status}."
                    )

                messages.success(request, "Blood issue recorded successfully.")
                return redirect("bloodbank:blood_stock")

            except (ValueError, ValidationError) as exc:
                form.add_error(None, str(exc))
            except BloodCollection.DoesNotExist:
                form.add_error(None, "Selected blood unit was not found.")

    else:
        form = BloodIssueForm(customer=customer)

    return render(request, "bloodbank/issue_blood.html", {
        "form": form,
    })


# =====================================================
# STOCK REPORTS
# =====================================================

@login_required
def stock_reports(request):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    form = StockReportFilterForm(request.GET or None)

    units = BloodCollection.objects.filter(
        customer=customer
    ).select_related("donor").order_by("-collection_date", "-id")

    if form.is_valid():
        blood_group = form.cleaned_data.get("blood_group")
        component = form.cleaned_data.get("component")
        status = form.cleaned_data.get("status")
        from_date = form.cleaned_data.get("from_date")
        to_date = form.cleaned_data.get("to_date")

        if blood_group:
            units = units.filter(
                screening__confirmed_blood_group=blood_group,
                screening__blood_group_confirmed=True
            )

        if component:
            units = units.filter(component=component)

        if status:
            units = units.filter(status=status)

        if from_date:
            units = units.filter(collection_date__gte=from_date)

        if to_date:
            units = units.filter(collection_date__lte=to_date)

    return render(request, "bloodbank/stock_reports.html", {
        "form": form,
        "units": units,
        "total_units": units.count(),
    })


# =====================================================
# TRANSACTION HISTORY
# =====================================================

@login_required
def transaction_history(request):
    customer = get_bloodbank_customer(request)

    if customer is None:
        messages.error(request, "Hospital account is not linked.")
        return redirect("/hospital/")

    form = TransactionHistoryFilterForm(request.GET or None)

    records = BloodTransaction.objects.filter(
        customer=customer
    ).select_related(
        "collection", "collection__donor", "created_by"
    ).order_by("-transaction_date", "-id")

    if form.is_valid():
        transaction_type = form.cleaned_data.get("transaction_type")
        from_date = form.cleaned_data.get("from_date")
        to_date = form.cleaned_data.get("to_date")

        if transaction_type:
            records = records.filter(transaction_type=transaction_type)

        if from_date:
            records = records.filter(transaction_date__date__gte=from_date)

        if to_date:
            records = records.filter(transaction_date__date__lte=to_date)

    paginator = Paginator(records, 30)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "bloodbank/transaction_history.html", {
        "form": form,
        "page_obj": page_obj,
        "records": page_obj.object_list,
    })
