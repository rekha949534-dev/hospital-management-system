from django import forms
from django.forms import inlineformset_factory
from .models import (ItemCategory, Supplier, Department, Item, Purchase, PurchaseLine,
                     DepartmentIssue, DepartmentIssueLine, PurchaseReturn, StockTransaction)

class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

class CategoryForm(StyledModelForm):
    class Meta:
        model = ItemCategory
        fields = [
            "name",
            "description",
            "purchase_rate",
            "sale_rate",
        ]

        labels = {
            "name": "Category Name",
            "description": "Description",
            "purchase_rate": "Purchase Rate (₹)",
            "sale_rate": "Sale Rate (₹)",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Enter category name"
            }),
            "description": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Enter category description"
            }),
            "purchase_rate": forms.NumberInput(attrs={
                "placeholder": "Enter purchase rate",
                "min": "0",
                "step": "0.01"
            }),
            "sale_rate": forms.NumberInput(attrs={
                "placeholder": "Enter sale rate",
                "min": "0",
                "step": "0.01"
            }),
        }

class SupplierForm(StyledModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "contact_person", "phone", "email", "address", "gst_number", "active"]

class DepartmentForm(StyledModelForm):
    class Meta:
        model = Department
        fields = ["name", "description", "active"]


class ItemForm(StyledModelForm):
    class Meta:
        model = Item
        fields = [
            "name",
            "item_code",
            "category",
            "unit",
            "description",
            "reorder_level",
            "purchase_rate",
            "sale_rate",
            "active",
        ]

        labels = {
            "purchase_rate": "Purchase Rate (₹)",
            "sale_rate": "Sale Rate (₹)",
            "reorder_level": "Reorder Level",
        }

        widgets = {
            "purchase_rate": forms.NumberInput(attrs={
                "placeholder": "Enter purchase rate",
                "min": "0",
                "step": "0.01",
            }),
            "sale_rate": forms.NumberInput(attrs={
                "placeholder": "Enter sale rate",
                "min": "0",
                "step": "0.01",
            }),
            "reorder_level": forms.NumberInput(attrs={
                "placeholder": "Enter minimum stock level",
                "min": "0",
                "step": "0.01",
            }),
        }


class PurchaseForm(StyledModelForm):
    class Meta:
        model = Purchase
        fields = ["supplier", "invoice_no", "purchase_date", "notes"]
        widgets = {"purchase_date": forms.DateInput(attrs={"type":"date"})}

class PurchaseLineForm(StyledModelForm):
    class Meta:
        model = PurchaseLine
        fields = ["item", "quantity", "rate", "batch_no", "expiry_date"]
        widgets = {"expiry_date": forms.DateInput(attrs={"type":"date"})}

PurchaseLineFormSet = inlineformset_factory(Purchase, PurchaseLine, form=PurchaseLineForm, extra=3, can_delete=True)

class IssueForm(StyledModelForm):
    class Meta:
        model = DepartmentIssue
        fields = ["department", "issue_no", "issue_date", "remarks"]
        widgets = {"issue_date": forms.DateInput(attrs={"type":"date"})}

class IssueLineForm(StyledModelForm):
    class Meta:
        model = DepartmentIssueLine
        fields = ["item", "quantity"]

IssueLineFormSet = inlineformset_factory(DepartmentIssue, DepartmentIssueLine, form=IssueLineForm, extra=3, can_delete=True)

class ReturnForm(StyledModelForm):
    class Meta:
        model = PurchaseReturn
        fields = ["supplier", "item", "return_date", "quantity", "batch_no", "reason"]
        widgets = {"return_date": forms.DateInput(attrs={"type":"date"})}

class AdjustmentForm(StyledModelForm):
    class Meta:
        model = StockTransaction
        fields = ["item", "transaction_type", "quantity", "transaction_date", "batch_no", "expiry_date", "remarks"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type":"date"}), "expiry_date": forms.DateInput(attrs={"type":"date"})}
