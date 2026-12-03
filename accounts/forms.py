
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User, Customer


# =====================================================
# CUSTOMER CREATION FORM
# =====================================================

class CustomerCreationForm(forms.Form):

    # Customer Information

    customer_name = forms.CharField(
        max_length=200,
        label="Customer / Hospital Name"
    )

    phone = forms.CharField(
        max_length=20,
        required=False,
        label="Phone"
    )

    email = forms.EmailField(
        required=False,
        label="Email"
    )

    # Hospital Address Information

    hospital_location = forms.CharField(
        max_length=200,
        required=False,
        label="Hospital Location"
    )

    block = forms.CharField(
        max_length=100,
        required=False,
        label="Block"
    )

    state = forms.CharField(
        max_length=100,
        required=False,
        label="State",
        widget=forms.Select(attrs={
            "class": "form-control",
            "id": "id_state"
        })
    )

    district = forms.CharField(
        max_length=100,
        required=False,
        label="District",
        widget=forms.Select(attrs={
            "class": "form-control",
            "id": "id_district"
        })
    )

    pin_code = forms.CharField(
        max_length=10,
        required=False,
        label="PIN Code"
    )

    landmark = forms.CharField(
        max_length=200,
        required=False,
        label="Landmark"
    )

    # Login Account

    username = forms.CharField(
        max_length=150
    )

    password = forms.CharField(
        widget=forms.PasswordInput,
        min_length=8
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput
    )

    # Multiple Product Selection

    products = forms.MultipleChoiceField(
        choices=Customer.PRODUCT_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=True,
        label="Assign Products"
    )

    # License Information

    license_type = forms.ChoiceField(
        choices=[
            ("demo", "15 Days Demo"),
            ("free", "Free"),
            ("paid", "Paid"),
            ("lifetime", "Lifetime"),
        ]
    )

    validity_days = forms.IntegerField(
        min_value=1,
        initial=365,
        required=False
    )

    license_amount = forms.DecimalField(
        min_value=0,
        max_digits=10,
        decimal_places=2,
        initial=0,
        required=False
    )

    # Username Validation

    def clean_username(self):

        username = self.cleaned_data["username"]

        if User.objects.filter(
            username__iexact=username
        ).exists():

            raise forms.ValidationError(
                "This username already exists."
            )

        return username

    # Form Validation

    def clean(self):

        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        username = cleaned_data.get("username")

        if password and confirm_password:

            if password != confirm_password:

                self.add_error(
                    "confirm_password",
                    "Passwords do not match."
                )

        if password:

            user = User(username=username or "")

            try:
                validate_password(password, user=user)

            except ValidationError as error:

                self.add_error("password", error)

        license_type = cleaned_data.get("license_type")
        validity_days = cleaned_data.get("validity_days")

        if license_type in ("free", "paid") and not validity_days:

            self.add_error(
                "validity_days",
                "Please enter license validity in days."
            )

        return cleaned_data


# =====================================================
# CUSTOMER EDIT FORM
# =====================================================

class CustomerEditForm(forms.Form):

    # Customer Information

    customer_name = forms.CharField(
        max_length=200,
        label="Customer / Hospital Name"
    )

    phone = forms.CharField(
        max_length=20,
        required=False
    )

    email = forms.EmailField(
        required=False
    )

    # Hospital Address Information

    hospital_location = forms.CharField(
        max_length=200,
        required=False,
        label="Hospital Location"
    )

    block = forms.CharField(
        max_length=100,
        required=False,
        label="Block"
    )

    state = forms.CharField(
        max_length=100,
        required=False,
        label="State",
        widget=forms.Select(attrs={
            "class": "form-control",
            "id": "id_state"
        })
    )

    district = forms.CharField(
        max_length=100,
        required=False,
        label="District",
        widget=forms.Select(attrs={
            "class": "form-control",
            "id": "id_district"
        })
    )

    pin_code = forms.CharField(
        max_length=10,
        required=False,
        label="PIN Code"
    )

    landmark = forms.CharField(
        max_length=200,
        required=False,
        label="Landmark"
    )

    # Login Account

    username = forms.CharField(
        max_length=150
    )

    password = forms.CharField(
        widget=forms.PasswordInput,
        required=False,
        label="New Password",
        help_text="Leave blank to keep the existing password."
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
        required=False,
        label="Confirm New Password"
    )

    # Multiple Product Selection

    products = forms.MultipleChoiceField(
        choices=Customer.PRODUCT_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=True,
        label="Assign Products"
    )

    # License Information

    license_type = forms.ChoiceField(
        choices=Customer.LICENSE_CHOICES
    )

    license_status = forms.ChoiceField(
        choices=Customer.STATUS_CHOICES
    )

    validity_days = forms.IntegerField(
        min_value=1,
        required=False
    )

    license_amount = forms.DecimalField(
        min_value=0,
        max_digits=10,
        decimal_places=2,
        required=False
    )

    # Initialize Existing Customer Data

    def __init__(self, *args, customer=None, user=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.customer = customer
        self.user = user

        if customer:

            # Customer Information

            self.fields["customer_name"].initial = customer.customer_name
            self.fields["phone"].initial = customer.phone
            self.fields["email"].initial = customer.email

            # Address Information

            self.fields["hospital_location"].initial = customer.hospital_location
            self.fields["block"].initial = customer.block
            self.fields["state"].initial = customer.state
            self.fields["district"].initial = customer.district
            self.fields["pin_code"].initial = customer.pin_code
            self.fields["landmark"].initial = customer.landmark

            # Preserve Existing State and District Options

            self.fields["state"].widget.choices = [
                ("", "Select State"),
                (customer.state, customer.state)
            ] if customer.state else [
                ("", "Select State")
            ]

            self.fields["district"].widget.choices = [
                ("", "Select District"),
                (customer.district, customer.district)
            ] if customer.district else [
                ("", "Select District")
            ]

            # Existing Product Assignments

            assigned_products = list(
                customer.products.values_list(
                    "code",
                    flat=True
                )
            )

            # Fallback for old customers

            if not assigned_products and customer.product:

                assigned_products = [
                    customer.product
                ]

            self.fields["products"].initial = assigned_products

            # License Information

            self.fields["license_type"].initial = customer.license_type
            self.fields["license_status"].initial = customer.license_status
            self.fields["validity_days"].initial = customer.validity_days
            self.fields["license_amount"].initial = customer.license_amount

        # Existing Login Information

        if user:

            self.fields["username"].initial = user.username

    # Username Validation

    def clean_username(self):

        username = self.cleaned_data["username"]

        existing = User.objects.filter(
            username__iexact=username
        )

        if self.user:

            existing = existing.exclude(
                pk=self.user.pk
            )

        if existing.exists():

            raise forms.ValidationError(
                "This username already exists."
            )

        return username

    # Form Validation

    def clean(self):

        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password:

            if password != confirm_password:

                self.add_error(
                    "confirm_password",
                    "Passwords do not match."
                )

            else:

                try:
                    validate_password(
                        password,
                        user=self.user
                    )

                except ValidationError as error:

                    self.add_error("password", error)

        elif confirm_password:

            self.add_error(
                "password",
                "Please enter the new password."
            )

        license_type = cleaned_data.get("license_type")
        validity_days = cleaned_data.get("validity_days")

        if license_type in ("free", "paid") and not validity_days:

            self.add_error(
                "validity_days",
                "Please enter license validity in days."
            )

        return cleaned_data
