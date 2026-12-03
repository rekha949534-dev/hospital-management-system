
from django import forms
from django.forms import inlineformset_factory
from .models import PathologyPrintSettings

from hospital.models import Doctor as HospitalDoctor

from .models import (
    LabProfile,
    TestCategory,
    Doctor,
    LabTest,
    TestParameter,
    PathologyPatient,
    PathologyReceiptTest,
)


# =====================================================
# LAB PROFILE FORM
# =====================================================

class LabProfileForm(forms.ModelForm):
    class Meta:
        model = LabProfile
        exclude = ["customer", "created_at", "updated_at"]
        widgets = {
            "lab_name": forms.TextInput(attrs={"class": "form-control"}),
            "phone_number": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


# =====================================================
# TEST CATEGORY FORM
# =====================================================

class TestCategoryForm(forms.ModelForm):
    class Meta:
        model = TestCategory
        fields = ["category_name", "description", "is_active"]
        widgets = {
            "category_name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


# =====================================================
# DOCTOR FORM
# =====================================================

class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = ["doctor_name", "qualification", "phone", "is_active"]
        widgets = {
            "doctor_name": forms.TextInput(attrs={"class": "form-control"}),
            "qualification": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
        }



# =====================================================
# LAB TEST FORM
# =====================================================


class LabTestForm(forms.ModelForm):

    class Meta:
        model = LabTest

        fields = [
            "category",
            "test_name",
            "test_code",
            "test_type",
            "sample_type",
            "test_method",
            "normal_values",
            "remarks",
            "conditions",
            "test_charge",
            "report_type",
            "is_active",
        ]

        widgets = {
            "category": forms.Select(attrs={
                "class": "form-control"
            }),
            "test_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Test Name"
            }),
            "test_code": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Test Code"
            }),
            "test_type": forms.Select(attrs={
                "class": "form-control"
            }),
            "sample_type": forms.Select(attrs={
                "class": "form-control"
            }),
            "test_method": forms.TextInput(attrs={
                "class": "form-control"
            }),
            "normal_values": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3
            }),
            "remarks": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2
            }),
            "conditions": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2
            }),
            "test_charge": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0"
            }),
            "report_type": forms.Select(attrs={
                "class": "form-control"
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)

        super().__init__(*args, **kwargs)

        if customer:
            self.fields["category"].queryset = (
                TestCategory.objects.filter(
                    customer=customer,
                    is_active=True
                ).order_by("category_name")
            )
        else:
            self.fields["category"].queryset = TestCategory.objects.none()



# =====================================================
# TEST PARAMETER FORM
# =====================================================

class TestParameterForm(forms.ModelForm):
    class Meta:
        model = TestParameter
        fields = ["parameter_name", "unit", "normal_range", "display_order"]
        widgets = {
            "parameter_name": forms.TextInput(attrs={"class": "form-control"}),
            "unit": forms.TextInput(attrs={"class": "form-control"}),
            "normal_range": forms.TextInput(attrs={"class": "form-control"}),
            "display_order": forms.NumberInput(attrs={"class": "form-control"}),
        }



TestParameterFormSet = inlineformset_factory(
    LabTest,
    TestParameter,
    form=TestParameterForm,
    extra=3,
    can_delete=True,
    min_num=0,
    validate_min=False,
    max_num=50,
    validate_max=True
)



# =====================================================
# PATHOLOGY PATIENT REGISTRATION FORM
# =====================================================

class PathologyPatientForm(forms.ModelForm):

    class Meta:
        model = PathologyPatient

        fields = [
            "title",
            "patient_name",
            "guardian_relation",
            "guardian_name",
            "date_of_birth",
            "age",
            "gender",
            "phone",
            "email",
            "address",
            "hospital_referred_doctor",
        ]

        widgets = {
            "title": forms.Select(attrs={"class": "form-control"}),

            "patient_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter patient name"
            }),

            "guardian_relation": forms.Select(attrs={"class": "form-control"}),

            "guardian_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter guardian name"
            }),

            "date_of_birth": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "age": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Age",
                "min": "0"
            }),

            "gender": forms.Select(attrs={"class": "form-control"}),

            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Mobile number"
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Email address"
            }),

            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Patient address"
            }),

            "hospital_referred_doctor": forms.Select(attrs={
                "class": "form-control"
            }),
        }

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)
        super().__init__(*args, **kwargs)

        self.fields["hospital_referred_doctor"].required = False
        self.fields["hospital_referred_doctor"].label = "Referred Doctor"

        if customer:
            self.fields["hospital_referred_doctor"].queryset = (
                HospitalDoctor.objects.filter(
                    customer=customer,
                    is_active=True
                ).order_by("doctor_name")
            )
        else:
            self.fields["hospital_referred_doctor"].queryset = (
                HospitalDoctor.objects.none()
            )


# =====================================================
# RECEIPT TEST FORM
# =====================================================

class PathologyReceiptTestForm(forms.ModelForm):

    class Meta:
        model = PathologyReceiptTest
        fields = ["test"]
        widgets = {
            "test": forms.Select(attrs={"class": "form-control"})
        }

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)
        super().__init__(*args, **kwargs)

        if customer:
            self.fields["test"].queryset = LabTest.objects.filter(
                customer=customer,
                is_active=True
            )
        else:
            self.fields["test"].queryset = LabTest.objects.none()




class PathologyPrintSettingsForm(forms.ModelForm):

    class Meta:
        model = PathologyPrintSettings

        fields = [
            "header_image",
            "footer_image",
            "technician_name",
            "technician_signature",
            "authorized_signatory_name",
            "authorized_signature",
        ]

        widgets = {
            "header_image": forms.ClearableFileInput(attrs={
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "footer_image": forms.ClearableFileInput(attrs={
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "technician_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Technician Name"
            }),

            "technician_signature": forms.ClearableFileInput(attrs={
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),

            "authorized_signatory_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Authorized Signatory Name"
            }),

            "authorized_signature": forms.ClearableFileInput(attrs={
                "accept": ".jpg,.jpeg,.png,.bmp"
            }),
        }

    def validate_image(self, image):
        if image and not image.name.lower().endswith(
            (".jpg", ".jpeg", ".png", ".bmp")
        ):
            raise forms.ValidationError(
                "Only JPG, JPEG, PNG and BMP images are allowed."
            )
        return image

    def clean_header_image(self):
        return self.validate_image(
            self.cleaned_data.get("header_image")
        )

    def clean_footer_image(self):
        return self.validate_image(
            self.cleaned_data.get("footer_image")
        )

    def clean_technician_signature(self):
        return self.validate_image(
            self.cleaned_data.get("technician_signature")
        )

    def clean_authorized_signature(self):
        return self.validate_image(
            self.cleaned_data.get("authorized_signature")
        )

# =====================================================
# PATHOLOGY REPORT RESULT FORM
# =====================================================

from .models import PathologyReportResult


class PathologyReportResultForm(forms.ModelForm):

    class Meta:
        model = PathologyReportResult
        fields = [
            "result_value",
            "remarks",
        ]

        widgets = {
            "result_value": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Result"
            }),

            "remarks": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Remarks (Optional)"
            }),
        }
from decimal import Decimal
from django import forms
from .models import PathologyReceiptPayment


class PathologyReceiptPaymentForm(forms.ModelForm):

    class Meta:
        model = PathologyReceiptPayment
        fields = [
            "amount",
            "payment_method",
            "transaction_id",
            "remarks",
        ]

        widgets = {
            "amount": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "placeholder": "Enter payment amount",
            }),
            "payment_method": forms.Select(attrs={
                "class": "form-control",
            }),
            "transaction_id": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Transaction ID (optional)",
            }),
            "remarks": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Payment remarks",
            }),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")

        if amount is None or amount <= Decimal("0.00"):
            raise forms.ValidationError(
                "Payment amount must be greater than zero."
            )

        return amount


# =====================================================
# PATHOLOGY RECEIPT PAYMENT FORM
# =====================================================

from decimal import Decimal
from django import forms
from .models import PathologyReceiptPayment


class PathologyReceiptPaymentForm(forms.ModelForm):

    class Meta:
        model = PathologyReceiptPayment

        fields = [
            "amount",
            "payment_method",
            "transaction_id",
            "remarks",
        ]

        widgets = {
            "amount": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "placeholder": "Enter payment amount",
            }),

            "payment_method": forms.Select(attrs={
                "class": "form-control",
            }),

            "transaction_id": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Transaction ID",
            }),

            "remarks": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Payment remarks",
            }),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")

        if amount is None or amount <= Decimal("0.00"):
            raise forms.ValidationError(
                "Payment amount must be greater than zero."
            )

        return amount
