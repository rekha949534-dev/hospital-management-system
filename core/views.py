
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum

from accounts.models import Customer

@login_required(login_url="login")
def owner_dashboard(request):

    if not request.user.is_software_owner:
        messages.error(request, "Access denied. Software Owner only.")
        return redirect("customer_dashboard")

    today = timezone.localdate()

    customers = Customer.objects.all()

    # Total Customers
    total_customers = customers.count()

    # Active Licenses (not expired)
    active_licenses = customers.filter(
        license_status="active"
    ).filter(
        models_q_expiry(today)
    ).count()

    # Expired Licenses
    expired_licenses = customers.filter(
        license_expiry_date__lt=today
    ).count()

    # Suspended Licenses
    suspended_licenses = customers.filter(
        license_status="suspended"
    ).count()

    # Hospital Product Customers
    hospital_customers = customers.filter(
        product="hospital"
    ).count()

    # Pathology Product Customers
    pathology_customers = customers.filter(
        product="pathology"
    ).count()

    # Total recorded license amount
    total_license_amount = customers.aggregate(
        total=Sum("license_amount")
    )["total"] or 0

    context = {
        "total_customers": total_customers,
        "active_licenses": active_licenses,
        "expired_licenses": expired_licenses,
        "suspended_licenses": suspended_licenses,
        "hospital_customers": hospital_customers,
        "pathology_customers": pathology_customers,
        "total_license_amount": total_license_amount,
    }

    return render(
        request,
        "core/owner_dashboard.html",
        context
    )


def models_q_expiry(today):
    from django.db.models import Q

    return (
        Q(license_expiry_date__isnull=True)
        | Q(license_expiry_date__gte=today)
    )




@login_required(login_url="login")
def customer_dashboard(request):

    if request.user.is_software_owner:
        return redirect("owner_dashboard")

    customer = getattr(request.user, "customer", None)

    if customer is None:
        return redirect("account_inactive")

    if customer.product == "hospital":
        return redirect("hospital_dashboard")

    today = timezone.localdate()
    remaining_days = None

    if customer.license_expiry_date:
        remaining_days = (
            customer.license_expiry_date - today
        ).days

    return render(
        request,
        "core/customer_dashboard.html",
        {
            "customer": customer,
            "remaining_days": remaining_days,
        }
    )

def account_inactive(request):
    return render(request, "core/account_inactive.html")