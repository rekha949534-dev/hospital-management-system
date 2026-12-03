from django.urls import path
from . import views

app_name = "radiology"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    # Radiology Test Catalogue
    path("tests/", views.test_list, name="test_list"),
    path("tests/add/", views.test_add, name="test_add"),
    path("tests/<int:pk>/", views.test_detail, name="test_detail"),
    path("tests/<int:pk>/edit/", views.test_edit, name="test_edit"),
    path("tests/<int:pk>/toggle-status/", views.test_toggle_status, name="test_toggle_status"),

    # Booking and worklist
    path("bookings/", views.booking_list, name="booking_list"),
    path("worklist/", views.radiology_worklist, name="worklist"),
    path("bookings/add/", views.booking_add, name="booking_add"),

   path("bookings/<int:pk>/edit/", views.booking_edit, name="booking_edit"),
   path("bookings/<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),

    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/print/", views.booking_print, name="booking_print"),
    path("bookings/<int:pk>/status/", views.booking_status, name="booking_status"),
    path("bookings/<int:pk>/tests/<int:booking_test_id>/status/", views.booking_test_status, name="booking_test_status"),
    path(
    "bookings/<int:pk>/reports/delete/",
    views.report_delete_selected,
    name="report_delete_selected",
),

    # Patient data and history
    path("patients/<int:patient_id>/details/", views.patient_details_api, name="patient_details"),
    path("patients/<int:patient_id>/history/", views.patient_history, name="patient_history"),
    path("daily-register/", views.daily_register, name="daily_register"),

    # Images / PACS
    path("bookings/<int:pk>/images/add/", views.upload_image_reference, name="upload_image"),

    # Payments and receipt
    path("bookings/<int:pk>/payment/", views.add_payment, name="add_payment"),
    path(
        "bookings/<int:pk>/payments/<int:payment_id>/receipt/",
        views.payment_receipt, name="payment_receipt"
    ),

    # Booking-level legacy report support
    path("bookings/<int:pk>/report/", views.report_edit, name="report_edit"),
    path("bookings/<int:pk>/report/<int:report_id>/finalize/", views.report_finalize, name="report_finalize"),
    path("bookings/<int:pk>/report/amend/", views.report_amend, name="report_amend"),
    path("bookings/<int:pk>/report/<int:report_id>/print/", views.report_print, name="report_print"),

    # Test-wise report workflow
    path(
        "bookings/<int:pk>/tests/<int:booking_test_id>/report/",
        views.report_edit_test, name="report_edit_test"
    ),
    path(
        "bookings/<int:pk>/tests/<int:booking_test_id>/report/amend/",
        views.report_amend_test, name="report_amend_test"
    ),
]
