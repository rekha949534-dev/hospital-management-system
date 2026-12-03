from django import forms
from .models import HospitalExpense


class HospitalExpenseForm(forms.ModelForm):

    class Meta:
        model = HospitalExpense

        fields = [
            "expense_date",
            "category",
            "description",
            "amount",
            "payment_method",
            "reference_number",
            "paid_to",
            "remarks",
        ]

        widgets = {
            "expense_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                }
            ),

            "category": forms.Select(
                attrs={"class": "form-control"}
            ),

            "description": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter expense description",
                }
            ),

            "amount": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter amount",
                    "min": "0.01",
                    "step": "0.01",
                }
            ),

            "payment_method": forms.Select(
                attrs={"class": "form-control"}
            ),

            "reference_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Transaction / Reference number",
                }
            ),

            "paid_to": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Paid to",
                }
            ),

            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Additional remarks",
                }
            ),
        }