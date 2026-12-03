
from django.urls import path
from . import views

app_name = "bloodbank"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    # Donors
    path("donors/register/", views.donor_registration, name="donor_registration"),
    path("donors/list/", views.donor_list, name="donor_list"),
    path("donors/<int:donor_id>/", views.donor_detail, name="donor_detail"),
    path("donors/<int:donor_id>/edit/", views.donor_update, name="donor_update"),
    path("donors/<int:donor_id>/delete/", views.donor_delete, name="donor_delete"),
    path("donors/<int:donor_id>/application/print/", views.donor_application_print, name="donor_application_print"),

    # Blood Bank
    path("collection/", views.blood_collection, name="blood_collection"),
    path("stock/", views.blood_stock, name="blood_stock"),
    path("screening/<int:collection_id>/", views.blood_screening, name="blood_screening"),
    path("issue/", views.issue_blood, name="issue_blood"),
    path("stock-reports/", views.stock_reports, name="stock_reports"),
    path("transactions/", views.transaction_history, name="transaction_history"),
]
