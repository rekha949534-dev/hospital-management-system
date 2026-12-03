
from django.urls import path
from . import views

app_name = "billing"

urlpatterns = [
    # Dashboard
    path("", views.billing_dashboard, name="dashboard"),

    # Bills
    path("all-bills/", views.all_bills, name="all_bills"),

    # Patient Account
    path(
        "patient-account-history/",
        views.patient_account_history,
        name="patient_account_history",
    ),

    # Payment Collection
    path(
        "payment-collection/",
        views.payment_collection,
        name="payment_collection",
    ),

    # Outstanding Bills
    path(
        "outstanding-bills/",
        views.outstanding_bills,
        name="outstanding_bills",
    ),

    # Refund Management
    path(
        "refund-management/",
        views.refund_management,
        name="refund_management",
    ),

    # Reports
    path(
        "daily-collection-report/",
        views.daily_collection_report,
        name="daily_collection_report",
    ),
    path(
        "department-billing-report/",
        views.department_billing_report,
        name="department_billing_report",
    ),
    path(
    "discount-management/",
    views.discount_management,
    name="discount_management"
),
path("expenses/", views.expense_management, name="expense_management"),
path("expenses/add/", views.expense_create, name="expense_create"),
path("expenses/<int:expense_id>/edit/", views.expense_edit, name="expense_edit"),
path("expenses/<int:expense_id>/delete/", views.expense_delete, name="expense_delete"),
path("accounts-ledger/", views.accounts_ledger, name="accounts_ledger"),
]
