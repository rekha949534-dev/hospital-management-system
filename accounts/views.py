
from datetime import timedelta
from calendar import monthrange
from decimal import Decimal, InvalidOperation
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib import messages
from django.contrib.auth import login, logout, get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from django.db.models.deletion import ProtectedError
from .models import Customer, User, Product
from .models import Customer
from .forms import CustomerCreationForm
from .forms import CustomerEditForm
from django.db.models import Q

User = get_user_model()

def get_assigned_product_objects(selected_codes):
    """
    Ensure selected products exist and are active,
    then return their Product objects.
    """
    product_names = dict(Customer.PRODUCT_CHOICES)
    assigned_products = []

    for code in selected_codes:
        if code not in product_names:
            continue

        product, created = Product.objects.get_or_create(
            code=code,
            defaults={
                "name": product_names[code],
                "is_active": True,
            }
        )

        # Owner has explicitly selected this product.
        if not product.is_active:
            product.is_active = True
            product.save(update_fields=["is_active"])

        assigned_products.append(product)

    return assigned_products



# =====================================================
# USER LOGIN
# =====================================================



def user_login(request):

    def get_customer_dashboard(user):
        customer = getattr(user, "customer", None)

        if customer is None:
            return "customer_dashboard"

        assigned_products = customer.products.filter(
            is_active=True
        ).values_list("code", flat=True)

        assigned_products = set(assigned_products)

        if assigned_products == {"pathology"}:
            return "pathology_dashboard"

        if "hospital" in assigned_products:
            return "hospital_dashboard"

        if "pathology" in assigned_products:
            return "pathology_dashboard"

        return "customer_dashboard"

    if request.user.is_authenticated:

        if request.user.is_software_owner:
            return redirect("owner_dashboard")

        return redirect(get_customer_dashboard(request.user))

    if request.method == "POST":

        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():

            user = form.get_user()
            login(request, user)

            if user.is_software_owner:
                return redirect("owner_dashboard")

            return redirect(get_customer_dashboard(user))

        messages.error(request, "Invalid username or password.")

    else:
        form = AuthenticationForm()

    return render(
        request,
        "accounts/login.html",
        {"form": form}
    )


# =====================================================
# USER LOGOUT
# =====================================================

@login_required(login_url="login")
@require_POST
def user_logout(request):
    logout(request)
    return redirect("login")


# =====================================================
# SOFTWARE OWNER DASHBOARD
# =====================================================

@login_required(login_url="login")
def owner_dashboard(request):

    if not request.user.is_software_owner:
        messages.error(request, "Access denied.")
        return redirect("customer_dashboard")

    customers = Customer.objects.all().order_by("-created_at")

    return render(
        request,
        "accounts/owner_dashboard.html",
        {"customers": customers}
    )


# =====================================================
# CREATE NEW CUSTOMER
# =====================================================



@login_required(login_url="login")
def create_customer(request):

    if not request.user.is_software_owner:
        messages.error(request, "Only Software Owner can create customers.")
        return redirect("customer_dashboard")

    if request.method == "POST":

        form = CustomerCreationForm(request.POST)

        if form.is_valid():

            data = form.cleaned_data
            today = timezone.localdate()

            license_type = data["license_type"]
            selected_products = data["products"]

            if license_type == "demo":
                validity_days = 15
                expiry_date = today + timedelta(days=15)

            elif license_type in ("free", "paid"):
                validity_days = data["validity_days"]
                expiry_date = today + timedelta(days=validity_days)

            else:
                validity_days = 0
                expiry_date = None

            with transaction.atomic():

                customer = Customer.objects.create(

                    customer_name=data["customer_name"],
                    phone=data["phone"],
                    email=data["email"],

                    hospital_location=data["hospital_location"],
                    block=data["block"],
                    state=data["state"],
                    district=data["district"],
                    pin_code=data["pin_code"],
                    landmark=data["landmark"],

                    # Legacy field maintained for compatibility
                    product=selected_products[0],

                    license_type=license_type,
                    license_status="active",
                    license_start_date=today,
                    license_expiry_date=expiry_date,
                    validity_days=validity_days,
                    license_amount=data["license_amount"] or 0,

                    created_by=request.user,
                )

                # Assign all selected products
                assigned_products = get_assigned_product_objects(
                selected_products
)

                customer.products.set(assigned_products)

                user = User.objects.create_user(
                    username=data["username"],
                    password=data["password"],
                    email=data["email"],
                    role="customer",
                    customer=customer,
                    is_staff=False,
                    is_superuser=False,
                )

            messages.success(
                request,
                f"Customer created successfully. Login ID: {user.username}"
            )

            return redirect("owner_dashboard")

    else:
        form = CustomerCreationForm()

    return render(
        request,
        "accounts/create_customer.html",
        {"form": form}
    )


# =====================================================
# CUSTOMER LIST
# =====================================================

@login_required(login_url="login")
def customer_list(request):

    if not request.user.is_software_owner:
        return redirect("customer_dashboard")

    customers = Customer.objects.all().order_by("-created_at")

    # Search
    search = request.GET.get("search", "").strip()

    if search:
        customers = customers.filter(
            Q(customer_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(email__icontains=search) |
            Q(users__username__icontains=search)
        ).distinct()

    # Product Filter
    product = request.GET.get("product", "")

    if product in ["hospital", "pathology"]:
        customers = customers.filter(
            products__code=product
        ).distinct()

    # License Type Filter
    license_type = request.GET.get("license_type", "")

    if license_type in ["demo", "free", "paid", "lifetime"]:
        customers = customers.filter(
            license_type=license_type
        )

    # License Status Filter
    status = request.GET.get("status", "")

    if status in ["active", "suspended", "inactive"]:
        customers = customers.filter(
            license_status=status
        )

    return render(
        request,
        "accounts/customer_list.html",
        {
            "customers": customers,
            "search": search,
            "selected_product": product,
            "selected_license": license_type,
            "selected_status": status,
        }
    )

# =====================================================
# MANAGE CUSTOMER LICENSE
# =====================================================

@login_required(login_url="login")
def manage_license(request, customer_id):

    if not request.user.is_software_owner:
        return redirect("customer_dashboard")

    customer = get_object_or_404(Customer, id=customer_id)

    if request.method == "POST":

        action = request.POST.get("action")
        today = timezone.localdate()

        # ---------------------------------------------
        # ACTIVATE LICENSE
        # ---------------------------------------------

        if action == "activate":

            customer.license_status = "active"

        # ---------------------------------------------
        # SUSPEND LICENSE
        # ---------------------------------------------

        elif action == "suspend":

            customer.license_status = "suspended"

        # ---------------------------------------------
        # RENEW LICENSE
        # ---------------------------------------------

        elif action == "renew":

            plan = request.POST.get("renewal_plan")

            plans = {
                "15": 15,
                "30": 30,
                "90": 90,
            }

            amount_text = request.POST.get("license_amount", "0")

            try:

                amount = Decimal(amount_text)

                if not amount.is_finite() or amount < 0:
                    raise InvalidOperation

            except (InvalidOperation, ValueError, TypeError):

                messages.error(
                    request,
                    "Please enter a valid license amount."
                )

                return redirect(
                    "manage_license",
                    customer_id=customer.id
                )

            customer.license_start_date = today
            customer.license_status = "active"
            customer.license_amount = amount

            # 15, 30 and 90 Days

            if plan in plans:

                days = plans[plan]

                base_date = today

                if (
                    customer.license_expiry_date
                    and customer.license_expiry_date > today
                ):
                    base_date = customer.license_expiry_date

                customer.license_type = "paid"
                customer.validity_days = days
                customer.license_expiry_date = (
                    base_date + timedelta(days=days)
                )

            # 6 Months, 1 Year and 2 Years

            elif plan in ("6months", "1year", "2years"):

                months = {
                    "6months": 6,
                    "1year": 12,
                    "2years": 24,
                }[plan]

                base_date = today

                if (
                    customer.license_expiry_date
                    and customer.license_expiry_date > today
                ):
                    base_date = customer.license_expiry_date

                month_index = base_date.month - 1 + months

                new_year = base_date.year + month_index // 12
                new_month = month_index % 12 + 1

                new_day = min(
                    base_date.day,
                    monthrange(new_year, new_month)[1]
                )

                new_expiry = base_date.replace(
                    year=new_year,
                    month=new_month,
                    day=new_day
                )

                customer.license_type = "paid"
                customer.license_expiry_date = new_expiry

                customer.validity_days = (
                    new_expiry - today
                ).days

            # LIFETIME

            elif plan == "lifetime":

                customer.license_type = "lifetime"
                customer.validity_days = 0
                customer.license_expiry_date = None

            else:

                messages.error(
                    request,
                    "Please select a valid renewal plan."
                )

                return redirect(
                    "manage_license",
                    customer_id=customer.id
                )

        else:

            messages.error(request, "Invalid action.")

            return redirect(
                "manage_license",
                customer_id=customer.id
            )

        customer.save()

        messages.success(
            request,
            "License updated successfully."
        )

        return redirect("customer_list")

    return render(
        request,
        "accounts/manage_license.html",
        {"customer": customer}
    )



@login_required(login_url="login")
@transaction.atomic
def edit_customer(request, customer_id):

    if not request.user.is_software_owner:
        messages.error(request, "Access denied. Software Owner only.")
        return redirect("customer_dashboard")

    customer = get_object_or_404(Customer, pk=customer_id)
    customer_users = customer.users.all()

    if customer_users.count() != 1:
        messages.error(
            request,
            "This customer does not have exactly one linked user account. "
            "Please resolve the account before editing."
        )
        return redirect("customer_list")

    user = customer_users.first()

    if request.method == "POST":

        form = CustomerEditForm(
            request.POST,
            customer=customer,
            user=user
        )

        if form.is_valid():

            data = form.cleaned_data
            selected_products = data["products"]

            if not selected_products:
                messages.error(request, "Please assign at least one product.")
                return redirect("edit_customer", customer_id=customer.id)

            # Customer Information
            customer.customer_name = data["customer_name"]
            customer.phone = data["phone"]
            customer.email = data["email"]

            # Address Information
            customer.hospital_location = data["hospital_location"]
            customer.block = data["block"]
            customer.state = data["state"]
            customer.district = data["district"]
            customer.pin_code = data["pin_code"]
            customer.landmark = data["landmark"]

            # Maintain legacy product field
            customer.product = selected_products[0]

            # License Information
            customer.license_type = data["license_type"]
            customer.license_status = data["license_status"]
            customer.validity_days = data["validity_days"] or 0
            customer.license_amount = data["license_amount"] or 0

            # Login Account
            user.username = data["username"]
            user.customer = customer

            if data["password"]:
                user.set_password(data["password"])

            customer.save()

            # Multiple Product Assignment
            assigned_products = get_assigned_product_objects(
               selected_products
)

            customer.products.set(assigned_products)

            user.save()

            messages.success(
                request,
                "Customer details updated successfully."
            )

            return redirect("customer_list")

    else:

        form = CustomerEditForm(
            customer=customer,
            user=user
        )

    return render(
        request,
        "accounts/edit_customer.html",
        {
            "form": form,
            "customer": customer,
        }
    )


@login_required(login_url="login")
@require_POST
def delete_customer(request, customer_id):

    if not request.user.is_software_owner:
        messages.error(request, "Access denied. Software Owner only.")
        return redirect("customer_dashboard")

    customer = get_object_or_404(Customer, pk=customer_id)

    try:
        with transaction.atomic():
            with transaction.atomic():
                customer.users.all().delete()
                customer.delete()

        messages.success(
            request,
            "Customer and linked user account deleted successfully."
        )

    except ProtectedError:
        messages.error(
            request,
            "This customer has linked records and cannot be deleted. "
            "Please resolve the linked records first."
        )

    return redirect("customer_list")

@login_required(login_url="login")
def view_customer(request, customer_id):

    if not request.user.is_software_owner:
        messages.error(request, "Access denied. Software Owner only.")
        return redirect("customer_dashboard")

    customer = get_object_or_404(Customer, pk=customer_id)
    customer_users = customer.users.all()

    return render(
        request,
        "accounts/view_customer.html",
        {
            "customer": customer,
            "customer_users": customer_users,
        }
    )