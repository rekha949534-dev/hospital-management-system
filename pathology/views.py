
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.urls import reverse
from urllib.parse import urlencode
from decimal import Decimal, InvalidOperation
from django.http import JsonResponse

from hospital.models import Patient as HospitalPatient

from .models import (
    LabProfile,
    TestCategory,
    LabTest,
    TestParameter,
    Doctor,
    PathologyPatient,
    PathologyPrintSettings,
    PathologyReceipt,
    PathologyReceiptTest,
    PathologyReceiptPayment,
    PathologyReportResult,
)

from .forms import (
    TestCategoryForm,
    LabTestForm,
    TestParameterFormSet,
    PathologyPatientForm,
    PathologyPrintSettingsForm,
    PathologyReportResultForm,
    PathologyReceiptPaymentForm,
)


# =====================================================
# CUSTOMER ACCESS
# =====================================================

def get_pathology_customer(request):
    customer = getattr(request.user, "customer", None)

    if customer is None:
        return None

    if not customer.products.filter(
        code="pathology",
        is_active=True
    ).exists():
        return None

    return customer


# =====================================================
# PATHOLOGY DASHBOARD
# =====================================================

@login_required(login_url="login")
def pathology_dashboard(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    context = {
        "customer": customer,
        "total_tests": LabTest.objects.filter(
            customer=customer
        ).count(),

        "total_categories": TestCategory.objects.filter(
            customer=customer
        ).count(),

        "total_patients": PathologyPatient.objects.filter(
            customer=customer
        ).count(),
    }

    return render(
        request,
        "pathology/dashboard.html",
        context
    )


# =====================================================
# PATHOLOGY PATIENT REGISTRATION
# NEW PATIENT + HOSPITAL OPD PATIENT
# =====================================================


@login_required(login_url="login")
@transaction.atomic
def pathology_patient_add(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(request, "Pathology access is not assigned to your account.")
        return redirect("customer_dashboard")

    hospital_patient_id = (
        request.GET.get("hospital_patient_id")
        or request.POST.get("hospital_patient_id")
    )

    hospital_patient = None

    if hospital_patient_id:
        hospital_patient = get_object_or_404(
            HospitalPatient,
            id=hospital_patient_id,
            customer=customer,
            is_active=True
        )

        existing_patient = PathologyPatient.objects.filter(
            customer=customer,
            hospital_patient=hospital_patient
        ).first()

        if existing_patient:
            messages.info(
                request,
                "This Hospital patient is already registered in Pathology."
            )
            return redirect("pathology_patient_list")

    if request.method == "POST":

        form = PathologyPatientForm(
            request.POST,
            customer=customer
        )

        selected_test_ids = request.POST.getlist("selected_tests")
        registration_error = None

        try:
            discount = Decimal(request.POST.get("discount") or "0")
            paid_amount = Decimal(request.POST.get("paid_amount") or "0")
        except InvalidOperation:
            discount = Decimal("0")
            paid_amount = Decimal("0")
            registration_error = "Please enter valid Discount and Paid Amount."

        payment_method = request.POST.get("payment_method", "Cash")
        transaction_id = request.POST.get("transaction_id", "").strip()

        if not selected_test_ids:
            registration_error = "Please select at least one test."

        if discount < 0 or paid_amount < 0:
            registration_error = "Discount and Paid Amount cannot be negative."

        valid_payment_methods = dict(
            PathologyReceiptPayment.PAYMENT_METHOD_CHOICES
        )

        if payment_method not in valid_payment_methods:
            registration_error = "Please select a valid payment method."

        selected_tests = LabTest.objects.filter(
            customer=customer,
            is_active=True,
            id__in=selected_test_ids
        ).order_by("id")

        if len(selected_test_ids) != selected_tests.count():
            registration_error = "One or more selected tests are invalid."

        total_amount = sum(
            (test.test_charge for test in selected_tests),
            Decimal("0.00")
        )

        if discount > total_amount:
            registration_error = "Discount cannot be greater than Total Amount."

        net_amount = total_amount - discount

        if paid_amount > net_amount:
            registration_error = "Paid Amount cannot be greater than Net Amount."

        if form.is_valid() and not registration_error:

            patient = form.save(commit=False)
            patient.customer = customer

            if hospital_patient:
                patient.hospital_patient = hospital_patient

            patient.save()

            patient.patient_code = (
                f"PAT-{timezone.localdate():%Y%m%d}-{patient.pk:05d}"
            )
            patient.save(update_fields=["patient_code"])

            if paid_amount >= net_amount:
                payment_status = "PAID"
            elif paid_amount > 0:
                payment_status = "PARTIAL"
            else:
                payment_status = "DUE"

            # Create Receipt with temporary unique number
            receipt = PathologyReceipt.objects.create(
                customer=customer,
                patient=patient,
                receipt_no=f"TEMP-{customer.pk}-{timezone.now().timestamp()}",
                total_amount=total_amount,
                discount=discount,
                paid_amount=paid_amount,
                payment_status=payment_status,
                created_by=request.user,
            )

            # Generate final receipt number
            receipt.receipt_no = (
                f"PATH-{timezone.localdate():%Y%m%d}-{receipt.pk:05d}"
            )
            receipt.save(update_fields=["receipt_no"])

            # Save selected tests
            for test in selected_tests:
                PathologyReceiptTest.objects.create(
                    receipt=receipt,
                    test=test,
                    test_name=test.test_name,
                    test_code=test.test_code,
                    test_charge=test.test_charge,
                )

            # Save payment only when amount is greater than zero
            if paid_amount > 0:
                PathologyReceiptPayment.objects.create(
                    receipt=receipt,
                    amount=paid_amount,
                    payment_method=payment_method,
                    transaction_id=transaction_id,
                    remarks="Initial payment at patient registration",
                )

            messages.success(
                request,
                f"Patient registered successfully. "
                f"Patient ID: {patient.patient_code}. "
                f"Receipt No: {receipt.receipt_no}"
            )

            return redirect("pathology_patient_list")

        if registration_error:
            messages.error(request, registration_error)

    else:

        initial_data = {}

        if hospital_patient:

            title = hospital_patient.title

            if title == "Master":
                title = "Child"

            gender = (
                hospital_patient.gender or ""
            ).capitalize()

            initial_data = {
                "title": title,
                "patient_name": hospital_patient.patient_name,
                "guardian_relation": hospital_patient.guardian_relation,
                "guardian_name": hospital_patient.guardian_name,
                "date_of_birth": getattr(
                    hospital_patient,
                    "date_of_birth",
                    None
                ),
                "age": hospital_patient.age,
                "gender": gender,
                "phone": hospital_patient.phone,
                "email": hospital_patient.email,
                "address": hospital_patient.address,
                "hospital_referred_doctor": (
                    hospital_patient.referred_doctor_id
                ),
            }

        form = PathologyPatientForm(
            customer=customer,
            initial=initial_data
        )

    available_tests = LabTest.objects.filter(
        customer=customer,
        is_active=True
    ).select_related("category").order_by("test_name")

    return render(
        request,
        "pathology/patient_form.html",
        {
            "form": form,
            "page_title": "Patient Registration",
            "customer": customer,
            "hospital_patient": hospital_patient,
            "available_tests": available_tests,
            "selected_test_ids": (
                request.POST.getlist("selected_tests")
                if request.method == "POST"
                else []
            ),
        }
    )

# =====================================================
# HOSPITAL OPD PATIENT LIST FOR PATHOLOGY
# =====================================================

@login_required(login_url="login")
def pathology_opd_patient_list(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    patients = HospitalPatient.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("-created_at")

    search = request.GET.get("q", "").strip()

    if search:
        patients = patients.filter(
            Q(patient_name__icontains=search)
            | Q(patient_code__icontains=search)
            | Q(phone__icontains=search)
            | Q(guardian_name__icontains=search)
        )

    # Exclude patients already registered in Pathology
    already_registered_ids = PathologyPatient.objects.filter(
        customer=customer,
        hospital_patient__isnull=False
    ).values_list(
        "hospital_patient_id",
        flat=True
    )

    patients = patients.exclude(
        id__in=already_registered_ids
    )

    return render(
        request,
        "pathology/opd_patient_list.html",
        {
            "patients": patients,
            "search": search,
            "total_patients": patients.count(),
        }
    )


# =====================================================
# SELECT HOSPITAL OPD PATIENT
# =====================================================

@login_required(login_url="login")
def pathology_opd_patient_select(request, patient_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    hospital_patient = get_object_or_404(
        HospitalPatient,
        id=patient_id,
        customer=customer,
        is_active=True
    )

    existing_patient = PathologyPatient.objects.filter(
        customer=customer,
        hospital_patient=hospital_patient
    ).first()

    if existing_patient:
        messages.info(
            request,
            "This OPD patient is already registered in Pathology."
        )
        return redirect("pathology_patient_list")

    url = reverse("pathology_patient_add")
    query_string = urlencode({
        "hospital_patient_id": hospital_patient.id
    })

    return redirect(f"{url}?{query_string}")



# =====================================================
# PATHOLOGY PATIENT LIST
# =====================================================

@login_required(login_url="login")
def pathology_patient_list(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    patients = PathologyPatient.objects.filter(
        customer=customer
    ).select_related(
        "referred_doctor",
        "hospital_patient",
        "hospital_referred_doctor"
    ).prefetch_related(
        "receipts"
    ).order_by("-id")

    search = request.GET.get("q", "").strip()

    if search:
        patients = patients.filter(
            Q(patient_name__icontains=search)
            | Q(patient_code__icontains=search)
            | Q(phone__icontains=search)
            | Q(guardian_name__icontains=search)
        )

    return render(
        request,
        "pathology/patient_list.html",
        {
            "patients": patients,
            "search": search,
            "total_patients": patients.count(),
        }
    )

# =====================================================
# PATHOLOGY RECEIPT PRINT
# =====================================================

@login_required(login_url="login")
def pathology_receipt_print(request, receipt_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipt = get_object_or_404(
        PathologyReceipt.objects.select_related(
            "patient",
            "customer",
            "created_by"
        ).prefetch_related(
            "receipt_tests",
            "payments"
        ),
        id=receipt_id,
        customer=customer
    )

    print_settings, created = PathologyPrintSettings.objects.get_or_create(
        customer=customer
    )

    return render(
        request,
        "pathology/receipt_print.html",
        {
            "receipt": receipt,
            "patient": receipt.patient,
            "receipt_tests": receipt.receipt_tests.all(),
            "payments": receipt.payments.all(),
            "print_settings": print_settings,
            "customer": customer,
        }
    )


# =====================================================
# TEST LIST
# =====================================================

@login_required(login_url="login")
def pathology_test_list(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    tests = LabTest.objects.filter(
        customer=customer
    ).select_related(
        "category"
    ).order_by("test_name")

    search = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "").strip()

    if search:
        tests = tests.filter(
            Q(test_name__icontains=search)
            | Q(test_code__icontains=search)
            | Q(category__category_name__icontains=search)
        )

    if category_id:
        tests = tests.filter(
            category_id=category_id
        )

    categories = TestCategory.objects.filter(
        customer=customer,
        is_active=True
    ).order_by("category_name")

    context = {
        "tests": tests,
        "categories": categories,
        "search": search,
        "selected_category": category_id,
        "total_tests": tests.count(),
    }

    return render(
        request,
        "pathology/test_list.html",
        context
    )


# =====================================================
# ADD TEST
# =====================================================


# =====================================================
# ADD TEST WITH MULTIPLE PARAMETERS
# =====================================================

@login_required(login_url="login")
def pathology_test_add(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    if request.method == "POST":

        form = LabTestForm(
            request.POST,
            customer=customer
        )

        parameter_formset = TestParameterFormSet(
            request.POST,
            instance=LabTest()
        )

        if form.is_valid() and parameter_formset.is_valid():

            with transaction.atomic():

                test = form.save(commit=False)
                test.customer = customer
                test.save()

                parameter_formset.instance = test
                parameter_formset.save()

            messages.success(
                request,
                "Test and all parameters added successfully."
            )

            return redirect("pathology_test_list")

    else:

        form = LabTestForm(
            customer=customer
        )

        parameter_formset = TestParameterFormSet(
            instance=LabTest()
        )

    return render(
        request,
        "pathology/test_form.html",
        {
            "form": form,
            "parameter_formset": parameter_formset,
            "page_title": "Add New Test",
            "customer": customer,
        }
    )

# =====================================================
# EDIT TEST
# =====================================================


# =====================================================
# EDIT TEST WITH PARAMETERS
# =====================================================

@login_required(login_url="login")
def pathology_test_edit(request, test_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    test = get_object_or_404(
        LabTest,
        id=test_id,
        customer=customer
    )

    if request.method == "POST":

        form = LabTestForm(
            request.POST,
            instance=test,
            customer=customer
        )

        parameter_formset = TestParameterFormSet(
            request.POST,
            instance=test
        )

        if form.is_valid() and parameter_formset.is_valid():

            with transaction.atomic():

                form.save()
                parameter_formset.save()

            messages.success(
                request,
                "Test and parameters updated successfully."
            )

            return redirect("pathology_test_list")

    else:

        form = LabTestForm(
            instance=test,
            customer=customer
        )

        parameter_formset = TestParameterFormSet(
            instance=test
        )

    return render(
        request,
        "pathology/test_form.html",
        {
            "form": form,
            "parameter_formset": parameter_formset,
            "page_title": "Edit Test",
            "test": test,
            "customer": customer,
        }
    )



# =====================================================
# DELETE TEST
# =====================================================

@login_required(login_url="login")
def pathology_test_delete(request, test_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    test = get_object_or_404(
        LabTest,
        id=test_id,
        customer=customer
    )

    if request.method == "POST":

        test.delete()

        messages.success(
            request,
            "Test deleted successfully."
        )

        return redirect("pathology_test_list")

    return render(
        request,
        "pathology/test_confirm_delete.html",
        {"test": test}
    )


# =====================================================
# CATEGORY LIST
# =====================================================

@login_required(login_url="login")
def pathology_category_list(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    categories = TestCategory.objects.filter(
        customer=customer
    ).order_by("category_name")

    return render(
        request,
        "pathology/category_list.html",
        {"categories": categories}
    )


# =====================================================
# ADD CATEGORY
# =====================================================

@login_required(login_url="login")
def pathology_category_add(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    form = TestCategoryForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        category = form.save(commit=False)
        category.customer = customer
        category.save()

        messages.success(
            request,
            "Test category added successfully."
        )

        return redirect("pathology_category_list")

    return render(
        request,
        "pathology/category_form.html",
        {
            "form": form,
            "page_title": "Add Test Category"
        }
    )


# =====================================================
# EDIT CATEGORY
# =====================================================

@login_required(login_url="login")
def pathology_category_edit(request, category_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    category = get_object_or_404(
        TestCategory,
        id=category_id,
        customer=customer
    )

    form = TestCategoryForm(
        request.POST or None,
        instance=category
    )

    if request.method == "POST" and form.is_valid():

        form.save()

        messages.success(
            request,
            "Test category updated successfully."
        )

        return redirect("pathology_category_list")

    return render(
        request,
        "pathology/category_form.html",
        {
            "form": form,
            "page_title": "Edit Test Category",
            "category": category,
        }
    )


@login_required
def pathology_test_detail(request, test_id):
    customer = get_pathology_customer(request)

    if not customer:
        messages.error(
            request,
            "Pathology access is not available."
        )
        return redirect("hospital_dashboard")

    test = get_object_or_404(
        LabTest,
        id=test_id,
        customer=customer
    )

    parameters = TestParameter.objects.filter(
        test=test
    ).order_by("display_order", "id")

    return render(
        request,
        "pathology/test_detail.html",
        {
            "test": test,
            "parameters": parameters,
        }
    )
@login_required
def pathology_test_toggle_status(request, test_id):
    if request.method != "POST":
        return redirect("pathology_test_detail", test_id=test_id)

    customer = get_pathology_customer(request)

    if not customer:
        messages.error(request, "Pathology access is not available.")
        return redirect("hospital_dashboard")

    test = get_object_or_404(
        LabTest,
        id=test_id,
        customer=customer
    )

    test.is_active = not test.is_active
    test.save(update_fields=["is_active"])

    if test.is_active:
        messages.success(request, f"{test.test_name} is now Active.")
    else:
        messages.warning(request, f"{test.test_name} is now Inactive.")

    return redirect("pathology_test_detail", test_id=test.id)


@login_required(login_url="login")
def pathology_settings(request):
    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    settings, created = PathologyPrintSettings.objects.get_or_create(
        customer=customer
    )

    if request.method == "POST":
        form = PathologyPrintSettingsForm(
            request.POST,
            request.FILES,
            instance=settings
        )

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Pathology print settings saved successfully."
            )
            return redirect("pathology_settings")
    else:
        form = PathologyPrintSettingsForm(instance=settings)

    return render(
        request,
        "pathology/pathology_settings.html",
        {
            "form": form,
            "settings": settings,
        }
    )

# =====================================================
# PATHOLOGY REPORT ENTRY - RECEIPT LIST
# =====================================================

@login_required(login_url="login")
def pathology_report_entry(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipts = PathologyReceipt.objects.filter(
        customer=customer
    ).select_related(
        "patient"
    ).prefetch_related(
        "receipt_tests"
    ).order_by("-receipt_date", "-id")

    search = request.GET.get("q", "").strip()

    if search:
        receipts = receipts.filter(
            Q(receipt_no__icontains=search)
            | Q(patient__patient_name__icontains=search)
            | Q(patient__patient_code__icontains=search)
            | Q(patient__phone__icontains=search)
        )

    return render(
        request,
        "pathology/report_entry_list.html",
        {
            "receipts": receipts,
            "search": search,
            "total_receipts": receipts.count(),
        }
    )

# =====================================================
# PATHOLOGY REPORT RESULT ENTRY
# =====================================================
@login_required(login_url="login")
def pathology_report_result_entry(request, receipt_id):

    from decimal import Decimal, InvalidOperation
    from types import SimpleNamespace

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipt = get_object_or_404(
        PathologyReceipt.objects.select_related(
            "patient"
        ).prefetch_related(
            "receipt_tests__test__parameters",
            "receipt_tests__report_results"
        ),
        id=receipt_id,
        customer=customer
    )

    receipt_tests = receipt.receipt_tests.select_related(
        "test"
    ).prefetch_related(
        "test__parameters",
        "report_results"
    ).all()

    submitted_values = {}
    submitted_remarks = {}
    validation_failed = False

    def normalize_name(value):
        return " ".join((value or "").lower().split())

    def to_decimal(value):
        try:
            value = str(value or "").strip().replace(",", "")

            if not value:
                return None

            number = Decimal(value)

            if not number.is_finite():
                return None

            return number

        except (InvalidOperation, ValueError, TypeError):
            return None

    def calculated_value(value):
        return str(
            value.quantize(Decimal("0.01"))
        )

    if request.method == "POST":

        pending_results = []

        # -----------------------------------------
        # STEP 1: Collect submitted results
        # -----------------------------------------

        for receipt_test in receipt_tests:

            parameters = list(
                receipt_test.test.parameters.all()
            )

            existing_results = {
                result.parameter_id: result
                for result in receipt_test.report_results.all()
            }

            if parameters:

                values = {}
                auto_flags = {}

                for parameter in parameters:

                    field_name = (
                        f"result_{receipt_test.id}_{parameter.id}"
                    )

                    remarks_name = (
                        f"remarks_{receipt_test.id}_{parameter.id}"
                    )

                    auto_field_name = (
                        f"auto_calculated_{receipt_test.id}_{parameter.id}"
                    )

                    result_value = request.POST.get(
                        field_name,
                        ""
                    ).strip()

                    remarks = request.POST.get(
                        remarks_name,
                        ""
                    ).strip()

                    existing_result = existing_results.get(
                        parameter.id
                    )

                    # ---------------------------------
                    # Identify automatic/manual result
                    # ---------------------------------

                    if auto_field_name in request.POST:

                        is_auto = request.POST.get(
                            auto_field_name
                        ) in ["1", "true", "True", "yes"]

                    elif (
                        existing_result
                        and existing_result.is_auto_calculated
                        and result_value == existing_result.result_value
                    ):

                        # Backward compatibility until
                        # the template hidden field is added.
                        is_auto = True

                    else:
                        is_auto = False

                    auto_flags[parameter.id] = is_auto

                    submitted_values[
                        (receipt_test.id, parameter.id)
                    ] = result_value

                    submitted_remarks[
                        (receipt_test.id, parameter.id)
                    ] = remarks

                    values[
                        normalize_name(parameter.parameter_name)
                    ] = result_value

                pending_results.append({
                    "receipt_test": receipt_test,
                    "parameters": parameters,
                    "values": values,
                    "auto_flags": auto_flags,
                    "existing_results": existing_results,
                })

            else:

                result_value = request.POST.get(
                    f"result_{receipt_test.id}_none",
                    ""
                ).strip()

                remarks = request.POST.get(
                    f"remarks_{receipt_test.id}_none",
                    ""
                ).strip()

                submitted_values[
                    (receipt_test.id, None)
                ] = result_value

                submitted_remarks[
                    (receipt_test.id, None)
                ] = remarks

                pending_results.append({
                    "receipt_test": receipt_test,
                    "parameters": [],
                    "values": {},
                    "single_result": result_value,
                    "single_remarks": remarks,
                })

        # -----------------------------------------
        # STEP 2: Server-side CBC DLC validation
        # -----------------------------------------

        for item in pending_results:

            receipt_test = item["receipt_test"]

            test_name = normalize_name(
                receipt_test.test.test_name
            )

            is_cbc = (
                "complete blood count" in test_name
                or "(cbc)" in test_name
                or test_name == "cbc"
            )

            if not is_cbc:
                continue

            values = item["values"]

            dlc_names = [
                "neutrophils",
                "lymphocytes",
                "monocytes",
                "eosinophils",
                "basophils",
            ]

            dlc_values = [
                to_decimal(values.get(name))
                for name in dlc_names
            ]

            if all(value is not None for value in dlc_values):

                dlc_total = sum(
                    dlc_values,
                    Decimal("0")
                )

                if dlc_total > Decimal("100"):

                    validation_failed = True

                    messages.error(
                        request,
                        (
                            f"CBC DLC total is {dlc_total}%. "
                            "Neutrophils, Lymphocytes, Monocytes, "
                            "Eosinophils and Basophils ka total "
                            "100% se zyada nahi ho sakta. "
                            "Results correct karein."
                        )
                    )

                    break

        # -----------------------------------------
        # STEP 3: Server-side auto calculations
        # -----------------------------------------

        if not validation_failed:

            for item in pending_results:

                if not item["parameters"]:
                    continue

                receipt_test = item["receipt_test"]

                test_name = normalize_name(
                    receipt_test.test.test_name
                )

                values = item["values"]
                auto_flags = item["auto_flags"]

                def get_value(name):
                    return to_decimal(
                        values.get(normalize_name(name))
                    )

                def set_calculated(name, result):

                    key = normalize_name(name)

                    parameter = next(
                        (
                            p for p in item["parameters"]
                            if normalize_name(p.parameter_name) == key
                        ),
                        None
                    )

                    if parameter is None:
                        return

                    current_value = values.get(key, "").strip()

                    is_already_auto = auto_flags.get(
                        parameter.id,
                        False
                    )

                    # Manual non-empty values are protected.
                    if current_value and not is_already_auto:
                        return

                    # If source values are missing/invalid,
                    # clear an old automatic value only.
                    if result is None:

                        if is_already_auto:

                            values[key] = ""

                            submitted_values[
                                (receipt_test.id, parameter.id)
                            ] = ""

                            auto_flags[parameter.id] = False

                        return

                    result_text = calculated_value(result)

                    values[key] = result_text

                    submitted_values[
                        (receipt_test.id, parameter.id)
                    ] = result_text

                    auto_flags[parameter.id] = True

                # =====================================
                # CBC CALCULATIONS
                # =====================================

                if (
                    "complete blood count" in test_name
                    or "(cbc)" in test_name
                    or test_name == "cbc"
                ):

                    hb = get_value("Haemoglobin")
                    rbc = get_value("RBC Count")
                    pcv = get_value("Haematocrit / PCV")

                    # MCH = Hb x 10 / RBC
                    if (
                        hb is not None
                        and rbc is not None
                        and rbc > 0
                    ):
                        set_calculated(
                            "MCH",
                            (hb * Decimal("10")) / rbc
                        )
                    else:
                        set_calculated("MCH", None)

                    # MCV = PCV x 10 / RBC
                    if (
                        pcv is not None
                        and rbc is not None
                        and rbc > 0
                    ):
                        set_calculated(
                            "MCV",
                            (pcv * Decimal("10")) / rbc
                        )
                    else:
                        set_calculated("MCV", None)

                    # MCHC = Hb x 100 / PCV
                    if (
                        hb is not None
                        and pcv is not None
                        and pcv > 0
                    ):
                        set_calculated(
                            "MCHC",
                            (hb * Decimal("100")) / pcv
                        )
                    else:
                        set_calculated("MCHC", None)

                # =====================================
                # LFT CALCULATIONS
                # =====================================

                if (
                    "liver function" in test_name
                    or test_name == "lft"
                    or " lft " in f" {test_name} "
                ):

                    total_bilirubin = get_value(
                        "Bilirubin Total"
                    )

                    direct_bilirubin = get_value(
                        "Bilirubin Direct"
                    )

                    total_protein = get_value(
                        "Total Protein"
                    )

                    albumin = get_value(
                        "Albumin"
                    )

                    # Indirect Bilirubin = Total - Direct
                    if (
                        total_bilirubin is not None
                        and direct_bilirubin is not None
                    ):

                        indirect = (
                            total_bilirubin - direct_bilirubin
                        )

                        if indirect >= 0:
                            set_calculated(
                                "Bilirubin Indirect",
                                indirect
                            )
                        else:
                            set_calculated(
                                "Bilirubin Indirect",
                                None
                            )
                    else:
                        set_calculated(
                            "Bilirubin Indirect",
                            None
                        )

                    # Globulin = Total Protein - Albumin
                    if (
                        total_protein is not None
                        and albumin is not None
                    ):

                        globulin = total_protein - albumin

                        if globulin > 0:

                            set_calculated(
                                "Globulin",
                                globulin
                            )

                            # A/G Ratio = Albumin / Globulin
                            if albumin >= 0:
                                set_calculated(
                                    "A/G Ratio",
                                    albumin / globulin
                                )
                            else:
                                set_calculated(
                                    "A/G Ratio",
                                    None
                                )

                        else:
                            set_calculated("Globulin", None)
                            set_calculated("A/G Ratio", None)

                    else:
                        set_calculated("Globulin", None)
                        set_calculated("A/G Ratio", None)

                # =====================================
                # LIPID PROFILE CALCULATIONS
                # =====================================

                if "lipid profile" in test_name:

                    triglycerides = get_value(
                        "Triglycerides"
                    )

                    cholesterol = get_value(
                        "Total Cholesterol"
                    )

                    hdl = get_value(
                        "HDL Cholesterol"
                    )

                    # VLDL = Triglycerides / 5
                    if (
                        triglycerides is not None
                        and triglycerides >= 0
                    ):
                        set_calculated(
                            "VLDL Cholesterol",
                            triglycerides / Decimal("5")
                        )
                    else:
                        set_calculated(
                            "VLDL Cholesterol",
                            None
                        )

                    # Total Cholesterol / HDL Ratio
                    if (
                        cholesterol is not None
                        and hdl is not None
                        and hdl > 0
                    ):
                        set_calculated(
                            "Total Cholesterol / HDL Ratio",
                            cholesterol / hdl
                        )
                    else:
                        set_calculated(
                            "Total Cholesterol / HDL Ratio",
                            None
                        )

        # -----------------------------------------
        # STEP 4: Save results only if valid
        # -----------------------------------------

        if not validation_failed:

            with transaction.atomic():

                for item in pending_results:

                    receipt_test = item["receipt_test"]

                    if item["parameters"]:

                        auto_flags = item["auto_flags"]

                        for parameter in item["parameters"]:

                            result_value = submitted_values.get(
                                (receipt_test.id, parameter.id),
                                ""
                            )

                            remarks = submitted_remarks.get(
                                (receipt_test.id, parameter.id),
                                ""
                            )

                            is_auto = (
                                auto_flags.get(parameter.id, False)
                                and bool(result_value)
                            )

                            PathologyReportResult.objects.update_or_create(
                                receipt_test=receipt_test,
                                parameter=parameter,
                                defaults={
                                    "result_value": result_value,
                                    "remarks": remarks,
                                    "entered_by": request.user,
                                    "is_auto_calculated": is_auto,
                                }
                            )

                    else:

                        result_value = item.get(
                            "single_result",
                            ""
                        )

                        remarks = item.get(
                            "single_remarks",
                            ""
                        )

                        result = PathologyReportResult.objects.filter(
                            receipt_test=receipt_test,
                            parameter__isnull=True
                        ).first()

                        if result:

                            result.result_value = result_value
                            result.remarks = remarks
                            result.entered_by = request.user
                            result.is_auto_calculated = False

                            result.save()

                        else:

                            PathologyReportResult.objects.create(
                                receipt_test=receipt_test,
                                parameter=None,
                                result_value=result_value,
                                remarks=remarks,
                                entered_by=request.user,
                                is_auto_calculated=False,
                            )

            messages.success(
                request,
                "Report results saved successfully."
            )

            return redirect(
                "pathology_report_result_entry",
                receipt_id=receipt.id
            )

    # -----------------------------------------
    # STEP 5: Prepare report data
    # -----------------------------------------

    report_data = []

    for receipt_test in receipt_tests:

        parameters = receipt_test.test.parameters.all()

        existing_results = {
            result.parameter_id: result
            for result in receipt_test.report_results.all()
        }

        parameter_rows = []

        for parameter in parameters:

            existing_result = existing_results.get(parameter.id)

            if request.method == "POST" and validation_failed:

                result_value = submitted_values.get(
                    (receipt_test.id, parameter.id),
                    ""
                )

                remarks = submitted_remarks.get(
                    (receipt_test.id, parameter.id),
                    ""
                )

                display_result = SimpleNamespace(
                    result_value=result_value,
                    remarks=remarks,
                    is_auto_calculated=False
                )

            else:
                display_result = existing_result

            parameter_rows.append({
                "parameter": parameter,
                "result": display_result,
            })

        single_result = existing_results.get(None)

        if request.method == "POST" and validation_failed:

            single_result = SimpleNamespace(
                result_value=submitted_values.get(
                    (receipt_test.id, None),
                    ""
                ),
                remarks=submitted_remarks.get(
                    (receipt_test.id, None),
                    ""
                )
            )

        report_data.append({
            "receipt_test": receipt_test,
            "parameter_rows": parameter_rows,
            "single_result": single_result,
        })

    return render(
        request,
        "pathology/report_result_entry.html",
        {
            "receipt": receipt,
            "patient": receipt.patient,
            "report_data": report_data,
        }
    )

@login_required(login_url="login")
def pathology_report_print(request, receipt_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipt = get_object_or_404(
        PathologyReceipt.objects.select_related(
            "patient"
        ).prefetch_related(
            "receipt_tests__test",
            "receipt_tests__report_results__parameter"
        ),
        id=receipt_id,
        customer=customer
    )

    patient = receipt.patient

    # Lab Profile
    lab_profile = LabProfile.objects.filter(
        customer=customer
    ).first()

    def get_profile_value(profile, field_names):
        if not profile:
            return ""

        for field_name in field_names:
            value = getattr(profile, field_name, None)
            if value:
                return value

        return ""

    lab_name = get_profile_value(
        lab_profile, ["lab_name", "name"]
    )

    lab_phone = get_profile_value(
        lab_profile, ["phone_number", "lab_phone_number", "phone"]
    )

    lab_email = get_profile_value(
        lab_profile, ["email", "lab_email"]
    )

    lab_address = get_profile_value(
        lab_profile, ["address", "lab_address"]
    )

    # Pathology Print Settings
    print_settings = PathologyPrintSettings.objects.filter(
        customer=customer
    ).first()

    header_image = (
        print_settings.header_image.url
        if print_settings and print_settings.header_image
        else None
    )

    footer_image = (
        print_settings.footer_image.url
        if print_settings and print_settings.footer_image
        else None
    )

    # Technician Details
    technician_name = (
        print_settings.technician_name
        if print_settings and print_settings.technician_name
        else "Technician"
    )

    technician_signature = (
        print_settings.technician_signature.url
        if print_settings and print_settings.technician_signature
        else None
    )

    # Authorized Signatory Details
    authorized_signatory = (
        print_settings.authorized_signatory_name
        if print_settings and print_settings.authorized_signatory_name
        else "Authorized Signatory"
    )

    authorized_signature = (
        print_settings.authorized_signature.url
        if print_settings and print_settings.authorized_signature
        else None
    )

    # Referred Doctor
    referred_by = "-"

    referred_doctor = getattr(patient, "referred_doctor", None)

    if referred_doctor:
        referred_by = (
            getattr(referred_doctor, "doctor_name", None)
            or getattr(referred_doctor, "name", None)
            or str(referred_doctor)
        )
    else:
        referred_by = (
            getattr(patient, "hospital_referred_doctor", None)
            or "-"
        )

    # Report Results
    report_tests = []
    report_dates = []

    for receipt_test in receipt.receipt_tests.select_related(
        "test"
    ).prefetch_related(
        "report_results__parameter"
    ).all():

        existing_results = list(
            receipt_test.report_results.select_related(
                "parameter"
            ).all()
        )

        result_map = {
            result.parameter_id: result
            for result in existing_results
        }

        parameters = TestParameter.objects.filter(
            test=receipt_test.test
        ).order_by("display_order", "id")

        parameter_rows = []

        if parameters.exists():

            for parameter in parameters:

                old_result = result_map.get(parameter.id)

                parameter_rows.append({
                    "parameter_name": parameter.parameter_name,
                    "result_value": (
                        old_result.result_value
                        if old_result else ""
                    ),
                    "unit": parameter.unit or "-",
                    "normal_range": parameter.normal_range or "-",
                })

                if old_result:
                    result_date = (
                        getattr(old_result, "updated_at", None)
                        or getattr(old_result, "created_at", None)
                    )
                    if result_date:
                        report_dates.append(result_date)

        else:

            single_result = result_map.get(None)

            parameter_rows.append({
                "parameter_name": receipt_test.test_name,
                "result_value": (
                    single_result.result_value
                    if single_result else ""
                ),
                "unit": "-",
                "normal_range": (
                    getattr(receipt_test.test, "normal_values", "") or "-"
                ),
            })

            if single_result:
                result_date = (
                    getattr(single_result, "updated_at", None)
                    or getattr(single_result, "created_at", None)
                )
                if result_date:
                    report_dates.append(result_date)

        report_tests.append({
            "test_name": receipt_test.test_name,
            "test_code": receipt_test.test_code,
            "parameter_rows": parameter_rows,
        })

    # Reported Date
    if report_dates:
        reported_on = max(report_dates)
    else:
        reported_on = timezone.localdate()

    return render(
        request,
        "pathology/report_print.html",
        {
            "receipt": receipt,
            "patient": patient,

            "lab_name": lab_name,
            "lab_phone": lab_phone,
            "lab_email": lab_email,
            "lab_address": lab_address,

            "header_image": header_image,
            "footer_image": footer_image,

            "report_tests": report_tests,

            "patient_name": patient.patient_name,
            "patient_code": patient.patient_code,
            "patient_age": getattr(patient, "age", "-"),
            "patient_gender": getattr(patient, "gender", "-"),
            "patient_phone": getattr(patient, "phone", "-"),

            "received_on": receipt.receipt_date,
            "reported_on": reported_on,
            "referred_by": referred_by,
            "lab_id": receipt.receipt_no,

            # Dynamic Technician Signature
            "technician_name": technician_name,
            "technician_signature": technician_signature,
            "technician_qualification": "",

            # Dynamic Authorized Signatory
            "authorized_signatory": authorized_signatory,
            "authorized_signature": authorized_signature,

            "report_note": (
                "All pathological tests must be evaluated with "
                "other test findings and clinical assessment for "
                "definitive diagnosis and treatment. "
                "This report is not valid for Medico-Legal purposes."
            ),
        }
    )

# =====================================================
# PATHOLOGY RECEIPT LIST AND SEARCH
# =====================================================


@login_required(login_url="login")
def pathology_receipt_list(request):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipts = PathologyReceipt.objects.filter(
        customer=customer
    ).select_related(
        "patient"
    ).prefetch_related(
        "payments"
    ).order_by("-receipt_date", "-id")

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()

    if search:
        receipts = receipts.filter(
            Q(receipt_no__icontains=search)
            | Q(patient__patient_name__icontains=search)
            | Q(patient__patient_code__icontains=search)
            | Q(patient__phone__icontains=search)
        )

    if status in ["PAID", "PARTIAL", "DUE"]:
        receipts = receipts.filter(payment_status=status)

    if from_date:
        receipts = receipts.filter(receipt_date__date__gte=from_date)

    if to_date:
        receipts = receipts.filter(receipt_date__date__lte=to_date)

    receipt_data = []

    total_collection = Decimal("0.00")
    total_due = Decimal("0.00")

    for receipt in receipts:

        net_amount = receipt.total_amount - receipt.discount
        due_amount = net_amount - receipt.paid_amount

        if due_amount < Decimal("0.00"):
            due_amount = Decimal("0.00")

        total_collection += receipt.paid_amount
        total_due += due_amount

        receipt_data.append({
            "receipt": receipt,
            "net_amount": net_amount,
            "due_amount": due_amount,
        })

    return render(
        request,
        "pathology/receipt_list.html",
        {
            "receipt_data": receipt_data,
            "search": search,
            "selected_status": status,
            "from_date": from_date,
            "to_date": to_date,
            "total_receipts": len(receipt_data),
            "total_collection": total_collection,
            "total_due": total_due,
        }
    )

# =====================================================
# PATHOLOGY DUE PAYMENT COLLECTION
# =====================================================

@login_required(login_url="login")
@transaction.atomic
def pathology_receipt_pay_due(request, receipt_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipt = get_object_or_404(
        PathologyReceipt.objects.select_for_update().select_related(
            "patient"
        ),
        id=receipt_id,
        customer=customer
    )

    net_amount = receipt.total_amount - receipt.discount
    due_amount = net_amount - receipt.paid_amount

    if due_amount <= Decimal("0.00"):
        messages.info(
            request,
            "This receipt has no pending payment."
        )
        return redirect("pathology_receipt_list")

    if request.method == "POST":

        form = PathologyReceiptPaymentForm(request.POST)

        if form.is_valid():

            amount = form.cleaned_data["amount"]

            if amount > due_amount:
                form.add_error(
                    "amount",
                    f"Payment cannot be greater than due amount ₹{due_amount}."
                )

            else:
                payment = form.save(commit=False)
                payment.receipt = receipt
                payment.save()

                receipt.paid_amount += amount

                if receipt.paid_amount >= net_amount:
                    receipt.payment_status = "PAID"
                elif receipt.paid_amount > 0:
                    receipt.payment_status = "PARTIAL"
                else:
                    receipt.payment_status = "DUE"

                receipt.save(
                    update_fields=[
                        "paid_amount",
                        "payment_status",
                    ]
                )

                messages.success(
                    request,
                    f"Payment of ₹{amount} received successfully."
                )

                return redirect(
                    "pathology_receipt_pay_due",
                    receipt_id=receipt.id
                )

    else:
        form = PathologyReceiptPaymentForm()

    payments = receipt.payments.all().order_by("-payment_date", "-id")

    return render(
        request,
        "pathology/receipt_payment.html",
        {
            "receipt": receipt,
            "patient": receipt.patient,
            "form": form,
            "net_amount": net_amount,
            "due_amount": due_amount,
            "payments": payments,
        }
    )

# =====================================================
# ADD MORE TESTS TO EXISTING PATHOLOGY RECEIPT
# =====================================================


@login_required(login_url="login")
@transaction.atomic
def pathology_add_more_tests(request, receipt_id):

    customer = get_pathology_customer(request)

    if customer is None:
        messages.error(
            request,
            "Pathology access is not assigned to your account."
        )
        return redirect("customer_dashboard")

    receipt = get_object_or_404(
        PathologyReceipt.objects.select_for_update().select_related(
            "patient"
        ),
        id=receipt_id,
        customer=customer
    )

    # Already added test IDs
    existing_test_ids = list(
        PathologyReceiptTest.objects.filter(
            receipt=receipt
        ).values_list("test_id", flat=True)
    )

    # Search query
    search_query = request.GET.get("q", "").strip()
        # AJAX Live Search
    if (
        request.method == "GET"
        and request.headers.get("x-requested-with") == "XMLHttpRequest"
    ):

        search_results = LabTest.objects.filter(
            customer=customer,
            is_active=True,
            test_name__icontains=search_query
        ).exclude(
            id__in=existing_test_ids
        ).select_related(
            "category"
        ).order_by("test_name")[:50]

        results = []

        for test in search_results:
            results.append({
                "id": test.id,
                "test_name": test.test_name,
                "category": (
                    test.category.category_name
                    if test.category else "-"
                ),
                "sample_type": test.sample_type or "-",
                "test_charge": str(test.test_charge),
            })

        return JsonResponse({
            "results": results
        })

    # POST: Add selected tests to existing receipt
    if request.method == "POST":

        selected_test_ids = request.POST.getlist("selected_tests")

        if not selected_test_ids:
            messages.error(
                request,
                "Please select at least one new test."
            )

        else:
            # Remove duplicate IDs
            selected_test_ids = list(set(selected_test_ids))

            selected_tests = LabTest.objects.filter(
                customer=customer,
                is_active=True,
                id__in=selected_test_ids
            ).exclude(
                id__in=existing_test_ids
            )

            if len(selected_test_ids) != selected_tests.count():

                messages.error(
                    request,
                    "One or more tests are invalid or already added to this receipt."
                )

            else:

                # Add new tests
                for test in selected_tests:
                    PathologyReceiptTest.objects.create(
                        receipt=receipt,
                        test=test,
                        test_name=test.test_name,
                        test_code=test.test_code,
                        test_charge=test.test_charge,
                    )

                # Recalculate total amount
                all_receipt_tests = PathologyReceiptTest.objects.filter(
                    receipt=receipt
                )

                new_total = sum(
                    (
                        item.test_charge
                        for item in all_receipt_tests
                    ),
                    Decimal("0.00")
                )

                receipt.total_amount = new_total

                # Calculate net amount
                net_amount = new_total - receipt.discount

                # Update payment status
                if receipt.paid_amount >= net_amount:
                    receipt.payment_status = "PAID"

                elif receipt.paid_amount > 0:
                    receipt.payment_status = "PARTIAL"

                else:
                    receipt.payment_status = "DUE"

                receipt.save(
                    update_fields=[
                        "total_amount",
                        "payment_status",
                    ]
                )

                messages.success(
                    request,
                    "New tests added successfully. Receipt amount updated."
                )

                # Reload Add More Tests page
                return redirect(
                    "pathology_add_more_tests",
                    receipt_id=receipt.id
                )

    # Initially show no tests
    available_tests = LabTest.objects.none()

    # Show matching tests only after searching
    
    if search_query:

      available_tests = LabTest.objects.filter(
        customer=customer,
        is_active=True,
        test_name__icontains=search_query
    ).exclude(
        id__in=existing_test_ids
    ).select_related(
        "category"
    ).order_by("test_name")


    # Already added tests
    receipt_tests = receipt.receipt_tests.select_related(
        "test"
    ).all()

    # Calculate receipt amounts
    net_amount = receipt.total_amount - receipt.discount
    due_amount = net_amount - receipt.paid_amount

    return render(
        request,
        "pathology/add_more_tests.html",
        {
            "receipt": receipt,
            "patient": receipt.patient,
            "available_tests": available_tests,
            "receipt_tests": receipt_tests,
            "net_amount": net_amount,
            "due_amount": due_amount,
            "search_query": search_query,
        }
    )
