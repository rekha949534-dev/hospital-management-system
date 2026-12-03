
from django import forms
from .models import IPDBedTransfer

from .models import (
    Doctor,
    Patient,
    OPDVisit,
    PatientPrintSettings,
    HospitalProfile,
    RadiologyPrintSettings,
)

class DoctorForm(forms.ModelForm):

    class Meta:
        model = Doctor

        fields = [
            "doctor_name",
            "qualification",
            "specialization",
            "registration_number",
            "gender",
            "phone",
            "email",
            "consultation_fee",
            "address",
            "is_active",
        ]

        widgets = {
            "doctor_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Doctor Name"
            }),
            "qualification": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Qualification"
            }),
            "specialization": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Specialization"
            }),
            "registration_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Registration Number"
            }),
            "gender": forms.Select(attrs={
                "class": "form-control"
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Phone Number"
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Email Address"
            }),
            "consultation_fee": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Consultation Fee",
                "step": "0.01"
            }),
            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Doctor Address"
            }),
        }

from .models import Patient



class PatientForm(forms.ModelForm):

    class Meta:
        model = Patient

        fields = [
            "title",
            "patient_name",
            "date_of_birth",
            "age",
            "gender",
            "guardian_relation",
            "guardian_name",
            "referred_doctor",
            "phone",
            "email",
            "address",
            "blood_group",
            "emergency_contact",
            "allergies",
            "medical_history",
            "is_active",
        ]

        widgets = {
            "title": forms.Select(attrs={
                "class": "form-control"
            }),

            "patient_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Patient Name"
            }),

            
            "date_of_birth": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "age": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Age"
            }),

            "gender": forms.Select(attrs={
                "class": "form-control"
            }),

            "guardian_relation": forms.Select(attrs={
                            "class": "form-control"
                        }),
            
            "guardian_name": forms.TextInput(attrs={
                        "class": "form-control",
                        "placeholder": "Enter Guardian Name"
                        }),

            "referred_doctor": forms.Select(attrs={
                "class": "form-control"
            }),

            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Phone Number"
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Email"
            }),

            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter Address"
            }),

            "blood_group": forms.Select(attrs={
                "class": "form-control"
            }),

            "emergency_contact": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Emergency Contact"
            }),

            "allergies": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter Allergies"
            }),

            "medical_history": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter Medical History"
            }),

            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }


class OPDVisitForm(forms.ModelForm):

    class Meta:
        model = OPDVisit

        fields = [
            "patient",
            "visit_date",
            "chief_complaint",
            "symptoms",
            "diagnosis",
            "treatment",
            "advice",
        ]

        widgets = {
            "patient": forms.Select(attrs={
                "class": "form-control"
            }),

            "visit_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "chief_complaint": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter chief complaint"
            }),

            "symptoms": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter symptoms"
            }),

            "diagnosis": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter diagnosis"
            }),

            "treatment": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter treatment"
            }),

            "advice": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Enter medical advice"
            }),
        }
class PatientPrintSettingsForm(forms.ModelForm):

    class Meta:
        model = PatientPrintSettings

        fields = [
            "header_image",
            "footer_image",
        ]

        widgets = {
            "header_image": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "footer_image": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),
        }

class RadiologyPrintSettingsForm(forms.ModelForm):

    class Meta:
        model = RadiologyPrintSettings

        fields = [
            "header_image",
            "footer_image",
            "reporting_radiologist_name",
            "reporting_radiologist_signature",
            "verified_by_name",
            "verified_by_signature",
        ]

        widgets = {
            "header_image": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "footer_image": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "reporting_radiologist_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Reporting Radiologist Name"
            }),

            "reporting_radiologist_signature": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "verified_by_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Verified By Name"
            }),

            "verified_by_signature": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),
        }

class HospitalProfileForm(forms.ModelForm):

    class Meta:
        model = HospitalProfile

        fields = [
            "hospital_name",
            "address",
            "phone",
            "email",
            "logo",
        ]

        widgets = {
            "hospital_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Hospital Name"
            }),

            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter Hospital Address"
            }),

            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Phone Number"
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Email Address"
            }),

            "logo": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),
        }

from django import forms
from .models import Bill, BillItem


class BillForm(forms.ModelForm):

    class Meta:
        model = Bill
        fields = [
            "patient",
            "opd_visit",
            "bill_date",
            "discount",
            "notes",
        ]

        widgets = {
            "patient": forms.Select(attrs={
                "class": "form-control"
            }),
            "opd_visit": forms.Select(attrs={
                "class": "form-control"
            }),
            "bill_date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),
            "discount": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01"
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3
            }),
        }


class BillItemForm(forms.ModelForm):

    class Meta:
        model = BillItem
        fields = [
            "description",
            "quantity",
            "unit_price",
        ]

        widgets = {
            "description": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter charge description"
            }),
            "quantity": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0.01",
                "step": "0.01"
            }),
            "unit_price": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01"
            }),
        }

from .models import Room, Bed, IPDAdmission


class RoomForm(forms.ModelForm):

    class Meta:
        model = Room
        fields = [
            "room_number",
            "room_type",
            "floor",
            "daily_charge",
            "is_active",
        ]

        widgets = {
            "room_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Room Number"
            }),
            "room_type": forms.Select(attrs={
                "class": "form-control"
            }),
            "floor": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Floor"
            }),
            "daily_charge": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01"
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }

from .models import Bed, Room

class BedForm(forms.ModelForm):
    class Meta:
        model = Bed
        fields = ["room", "bed_number", "is_active"]
        widgets = {
            "room": forms.Select(attrs={"class": "form-control"}),
            "bed_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Bed Number"
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }

from .models import IPDAdmission, Patient, Doctor, Bed

class IPDAdmissionForm(forms.ModelForm):
    class Meta:
        model = IPDAdmission
        fields = [
            "patient",
            "doctor",
            "bed",
            "admission_date",
            "admission_reason",
            "diagnosis",
            "notes",
        ]
        widgets = {
            "patient": forms.Select(attrs={"class": "form-control"}),
            "doctor": forms.Select(attrs={"class": "form-control"}),
            "bed": forms.Select(attrs={"class": "form-control"}),
            "admission_date": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"}
            ),
            "admission_reason": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "diagnosis": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "notes": forms.Textarea(
                attrs={"class": "form-control", "rows": 2}
            ),
        }
class IPDDischargeForm(forms.ModelForm):
    class Meta:
        model = IPDAdmission
        fields = [
            "discharge_date",
            "discharge_summary",
        ]

        widgets = {
            "discharge_date": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local"
                },
                format="%Y-%m-%dT%H:%M"
            ),
            "discharge_summary": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 5,
                    "placeholder": "Enter discharge summary..."
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["discharge_date"].input_formats = [
            "%Y-%m-%dT%H:%M"
        ]


class IPDBedTransferForm(forms.Form):

    new_bed = forms.ModelChoiceField(
        queryset=Bed.objects.none(),
        label="Select New Bed",
        widget=forms.Select(attrs={
            "class": "form-control"
        })
    )

    transfer_date = forms.DateTimeField(
        label="Transfer Date & Time",
        widget=forms.DateTimeInput(
            attrs={
                "class": "form-control",
                "type": "datetime-local"
            },
            format="%Y-%m-%dT%H:%M"
        ),
        input_formats=["%Y-%m-%dT%H:%M"]
    )

    reason = forms.CharField(
        label="Transfer Reason",
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Enter reason for bed transfer"
        })
    )
from .models import Appointment


class AppointmentForm(forms.ModelForm):

    class Meta:
        model = Appointment

        fields = [
            "patient",
            "doctor",
            "appointment_date",
            "appointment_time",
            "duration_minutes",
            "consultation_fee",
            "reason",
            "notes",
            "status",
        ]

        widgets = {
            "patient": forms.Select(attrs={
                "class": "form-control"
            }),

            "doctor": forms.Select(attrs={
                "class": "form-control"
            }),

            "appointment_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "appointment_time": forms.TimeInput(attrs={
                "class": "form-control",
                "type": "time"
            }),

            "duration_minutes": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "5",
                "step": "5"
            }),

            "consultation_fee": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01"
            }),

            "reason": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter appointment reason"
            }),

            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Additional notes"
            }),

            "status": forms.Select(attrs={
                "class": "form-control"
            }),
        }