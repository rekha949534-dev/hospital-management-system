
from django.urls import path
from . import views

urlpatterns = [
    path(
        "owner-dashboard/",
        views.owner_dashboard,
        name="owner_dashboard"
    ),

    path(
        "customer-dashboard/",
        views.customer_dashboard,
        name="customer_dashboard"
    ),

    path(
        "account-inactive/",
        views.account_inactive,
        name="account_inactive"
    ),
]
