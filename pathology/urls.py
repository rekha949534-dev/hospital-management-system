
from django.urls import path
from . import views

urlpatterns = [
    # Pathology Dashboard
    path("", views.pathology_dashboard, name="pathology_dashboard"),

    # Patient Registration
    path("patients/add/", views.pathology_patient_add, name="pathology_patient_add"),

    # Patient List
    path("patients/", views.pathology_patient_list, name="pathology_patient_list"),
    # Receipt Print
        # Receipt Management
    path("receipts/", views.pathology_receipt_list, name="pathology_receipt_list"),
    path("receipts/<int:receipt_id>/print/", views.pathology_receipt_print, name="pathology_receipt_print"),
    path("receipts/<int:receipt_id>/pay/", views.pathology_receipt_pay_due, name="pathology_receipt_pay_due"),

    path("reports/entry/", views.pathology_report_entry, name="pathology_report_entry"),

    path("reports/entry/<int:receipt_id>/", views.pathology_report_result_entry, name="pathology_report_result_entry"),

    path("reports/print/<int:receipt_id>/", views.pathology_report_print, name="pathology_report_print"),
    path(
    "receipts/<int:receipt_id>/add-more-tests/",
    views.pathology_add_more_tests,
    name="pathology_add_more_tests"
),


    # Hospital OPD Patient List
    path("patients/opd/", views.pathology_opd_patient_list, name="pathology_opd_patient_list"),

    # Select Hospital OPD Patient
    path(
        "patients/opd/<int:patient_id>/select/",
        views.pathology_opd_patient_select,
        name="pathology_opd_patient_select"
    ),

    # Test Catalogue
    path("tests/", views.pathology_test_list, name="pathology_test_list"),
    path("tests/add/", views.pathology_test_add, name="pathology_test_add"),
    path("tests/<int:test_id>/", views.pathology_test_detail, name="pathology_test_detail"),
    path("tests/<int:test_id>/toggle-status/", views.pathology_test_toggle_status, name="pathology_test_toggle_status"),
    path("tests/<int:test_id>/edit/", views.pathology_test_edit, name="pathology_test_edit"),
    path("tests/<int:test_id>/delete/", views.pathology_test_delete, name="pathology_test_delete"),

    # Test Categories
    path("categories/", views.pathology_category_list, name="pathology_category_list"),
    path("categories/add/", views.pathology_category_add, name="pathology_category_add"),
    path("categories/<int:category_id>/edit/", views.pathology_category_edit, name="pathology_category_edit"),
    # Pathology Settings
path("settings/", views.pathology_settings, name="pathology_settings"),
]
