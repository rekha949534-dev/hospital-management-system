
from django import forms

from .models import (
    RadiologyTest,
    RadiologyBooking,
    RadiologyBookingTest,
    RadiologyPayment,
    RadiologyImageReference,
    RadiologyReport,
)


class RadiologyTestForm(forms.ModelForm):
    class Meta:
        model = RadiologyTest
        exclude = ["customer", "created_at"]
        widgets = {
            "instructions": forms.Textarea(attrs={"rows": 3}),
            "preparation": forms.Textarea(attrs={"rows": 3}),
            "report_template": forms.Textarea(attrs={"rows": 4}),
        }



class RadiologyBookingForm(forms.ModelForm):

    tests = forms.ModelMultipleChoiceField(
        queryset=RadiologyTest.objects.none(),
        required=True,
        widget=forms.SelectMultiple(attrs={
            "class": "form-control",
            "id": "id_tests",
        }),
        label="Select Radiology Tests"
    )

    class Meta:
        model = RadiologyBooking
        fields = [
            "patient",
            "opd_visit",
            "ipd_admission",
            "referring_doctor",
            "clinical_indication",
            "priority",
            "booking_date",
            "appointment_slot",
            "technician_name",
            "room_equipment",
            "safety_screening",
            "discount",
            "repeat_of",
            "repeat_reason",
        ]

        widgets = {
            "patient": forms.Select(attrs={
                "class": "form-control",
                "id": "id_patient",
            }),
            "opd_visit": forms.Select(attrs={
                "class": "form-control",
                "id": "id_opd_visit",
            }),
            "ipd_admission": forms.Select(attrs={
                "class": "form-control",
                "id": "id_ipd_admission",
            }),
            "referring_doctor": forms.Select(attrs={
                "class": "form-control",
                "id": "id_referring_doctor",
            }),
            "clinical_indication": forms.Textarea(attrs={
                "rows": 3,
                "id": "id_clinical_indication",
            }),
            "booking_date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control",
            }),
            "safety_screening": forms.Textarea(attrs={
                "rows": 3,
                "class": "form-control",
            }),
            "repeat_reason": forms.Textarea(attrs={
                "rows": 2,
                "class": "form-control",
            }),
        }



class RadiologyPaymentForm(forms.ModelForm):
    amount = forms.DecimalField(
        min_value=0.01,
        max_digits=10,
        decimal_places=2,
        error_messages={"min_value": "Payment amount must be greater than zero."}
    )

    class Meta:
        model = RadiologyPayment
        fields = [
            "amount",
            "payment_method",
            "transaction_id",
            "remarks",
        ]


class RadiologyImageReferenceForm(forms.ModelForm):
    class Meta:
        model = RadiologyImageReference
        fields = [
            "image_file",
            "dicom_pacs_reference",
            "description",
        ]


class RadiologyReportForm(forms.ModelForm):
    class Meta:
        model = RadiologyReport
        fields = [
            "clinical_details",
            "technique",
            "findings",
            "impression",
            "recommendation",
        ]
        widgets = {
            "clinical_details": forms.Textarea(attrs={"rows": 3}),
            "technique": forms.Textarea(attrs={"rows": 3}),
            "findings": forms.Textarea(attrs={"rows": 6}),
            "impression": forms.Textarea(attrs={"rows": 4}),
            "recommendation": forms.Textarea(attrs={"rows": 3}),
        }
