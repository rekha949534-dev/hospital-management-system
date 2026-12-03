

from django.urls import path, include
from . import views

urlpatterns = [

    path("", views.hospital_dashboard, name="hospital_dashboard"),

    # Hospital Profile
    path("profile/", views.hospital_profile, name="hospital_profile"),

    # Billing
    path("billing/create/", views.create_bill, name="create_bill"),

    # Doctor Management
    path("doctors/", views.doctor_list, name="doctor_list"),
    path("doctors/add/", views.add_doctor, name="add_doctor"),
    path("doctors/edit/<int:doctor_id>/", views.edit_doctor, name="edit_doctor"),
    path("doctors/delete/<int:doctor_id>/", views.delete_doctor, name="delete_doctor"),
    path("doctors/view/<int:doctor_id>/", views.view_doctor, name="view_doctor"),

    # Patient Management
    path("patients/", views.patient_list, name="patient_list"),
    path("patients/add/", views.add_patient, name="add_patient"),
    path("patients/print-parchi/<int:patient_id>/", views.print_patient_parchi, name="print_patient_parchi"),
    path("patients/view/<int:patient_id>/", views.view_patient, name="view_patient"),
    path("patients/edit/<int:patient_id>/", views.edit_patient, name="edit_patient"),
    path("patients/delete/<int:patient_id>/", views.delete_patient, name="delete_patient"),

    # OPD Management
    path("opd/", views.opd_list, name="opd_list"),
    path("opd/add/", views.add_opd_visit, name="add_opd_visit"),
    path("opd/<int:opd_id>/", views.opd_detail, name="opd_detail"),
    path("opd/<int:opd_id>/edit/", views.edit_opd_visit, name="edit_opd_visit"),

        # =====================================
    # APPOINTMENT MANAGEMENT
    # =====================================

    path(
        "appointments/",
        views.appointment_list,
        name="appointment_list"
    ),

    path(
    "appointments/schedule/",
    views.doctor_appointment_schedule,
    name="doctor_appointment_schedule"
),

    path(
        "appointments/add/",
        views.add_appointment,
        name="add_appointment"
    ),

    path(
        "appointments/<int:appointment_id>/",
        views.appointment_detail,
        name="appointment_detail"
    ),

    path(
        "appointments/<int:appointment_id>/edit/",
        views.edit_appointment,
        name="edit_appointment"
    ),

    path(
        "appointments/<int:appointment_id>/cancel/",
        views.cancel_appointment,
        name="cancel_appointment"
    ),

    path(
        "appointments/<int:appointment_id>/print/",
        views.print_appointment,
        name="print_appointment"
    ),

    # =====================================
    # IPD MANAGEMENT
    # =====================================

    # IPD Dashboard
    path("ipd/", views.ipd_dashboard, name="ipd_home"),
    path("ipd/admissions/", views.ipd_dashboard, name="ipd_dashboard"),

    # Room Management
    path("ipd/rooms/", views.room_list, name="room_list"),
    path("ipd/rooms/add/", views.add_room, name="add_room"),
    path("ipd/rooms/<int:room_id>/edit/", views.edit_room, name="edit_room"),

    # Bed Management
    path("ipd/beds/", views.bed_list, name="bed_list"),
    path("ipd/beds/add/", views.add_bed, name="add_bed"),
    path("ipd/beds/<int:bed_id>/modify/", views.modify_bed, name="modify_bed"),

    # IPD Patient Admissions
    path("ipd/admissions/list/", views.ipd_admission_list, name="ipd_admission_list"),
    path("ipd/admissions/add/", views.add_ipd_admission, name="add_ipd_admission"),

    path(
        "ipd/admissions/<int:admission_id>/edit/",
        views.edit_ipd_admission,
        name="edit_ipd_admission"
    ),

    path(
        "ipd/admissions/<int:admission_id>/delete/",
        views.delete_ipd_admission,
        name="delete_ipd_admission"
    ),

    path(
        "ipd/admissions/<int:admission_id>/discharge/",
        views.discharge_ipd_admission,
        name="discharge_ipd_admission"
    ),

    path(
        "ipd/admissions/<int:admission_id>/",
        views.ipd_admission_detail,
        name="ipd_admission_detail"
    ),
    # IPD Bed Transfer
path(
    "ipd/transfer/",
    views.ipd_bed_transfer,
    name="ipd_bed_transfer"
),

path(
    "ipd/transfers/history/",
    views.ipd_transfer_history,
    name="ipd_transfer_history"
),

# IPD Patient History
path(
    "ipd/patient-history/",
    views.ipd_patient_history,
    name="ipd_patient_history"
),

path(
    "ipd/patient-history/<int:patient_id>/",
    views.ipd_patient_history_detail,
    name="ipd_patient_history_detail"
),
    # Patient Print Settings
    path(
        "patient-print-settings/",
        views.patient_print_settings,
        name="patient_print_settings"
    ),

    # Hospital Settings
    path("settings/", views.hospital_settings, name="hospital_settings"),

# Radiology Print Settings
path("radiology-settings/", views.radiology_print_settings, name="radiology_print_settings"),
    # Radiology Management
    path("radiology/", include("radiology.urls")),
     # Blood Bank Management
        path("bloodbank/", include("bloodbank.urls")),
        # Central Billing Management
path("billing/", include("billing.urls")),

   
]
