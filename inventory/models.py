from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from accounts.models import Customer


class TenantModel(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="%(class)s_records")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ItemCategory(TenantModel):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    purchase_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    sale_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "name"],
                name="inv_unique_category_customer"
            )
        ]

    def __str__(self):
        return self.name

class Supplier(TenantModel):
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    gst_number = models.CharField(max_length=30, blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["customer", "name"], name="inv_unique_supplier_customer")]
    def __str__(self): return self.name


class Department(TenantModel):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["customer", "name"], name="inv_unique_department_customer")]
    def __str__(self): return self.name


class Item(TenantModel):
    UNIT_CHOICES = [("Piece","Piece"),("Box","Box"),("Pack","Pack"),("Bottle","Bottle"),("Strip","Strip"),("Vial","Vial"),("Kg","Kg"),("Litre","Litre"),("Other","Other")]
    name = models.CharField(max_length=180)
    item_code = models.CharField(max_length=50)
    category = models.ForeignKey(ItemCategory, on_delete=models.PROTECT, related_name="items")
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default="Piece")
    description = models.TextField(blank=True)
    reorder_level = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    purchase_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    sale_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["customer", "item_code"], name="inv_unique_item_code_customer")]
    def __str__(self): return f"{self.item_code} - {self.name}"


class Purchase(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")
    invoice_no = models.CharField(max_length=80)
    purchase_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    class Meta:
        ordering = ["-purchase_date", "-id"]
        constraints = [models.UniqueConstraint(fields=["customer", "invoice_no"], name="inv_unique_invoice_customer")]
    def __str__(self): return self.invoice_no
    @property
    def total_amount(self):
        return sum((line.quantity * line.rate for line in self.lines.all()), 0)


class PurchaseLine(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    rate = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    expiry_date = models.DateField(null=True, blank=True)
    batch_no = models.CharField(max_length=80, blank=True)
    @property
    def amount(self): return self.quantity * self.rate


class StockTransaction(TenantModel):
    TYPES = [("PURCHASE","Purchase"),("ISSUE","Department Issue"),("RETURN","Purchase Return"),("ADJUST_IN","Adjustment In"),("ADJUST_OUT","Adjustment Out")]
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="stock_transactions")
    transaction_type = models.CharField(max_length=20, choices=TYPES)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    transaction_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=100, blank=True)
    batch_no = models.CharField(max_length=80, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    class Meta: ordering = ["-transaction_date", "-id"]


class DepartmentIssue(TenantModel):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    issue_no = models.CharField(max_length=40)
    issue_date = models.DateField(default=timezone.localdate)
    remarks = models.TextField(blank=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    class Meta:
        ordering = ["-issue_date", "-id"]
        constraints = [models.UniqueConstraint(fields=["customer", "issue_no"], name="inv_unique_issue_customer")]
    def __str__(self): return self.issue_no


class DepartmentIssueLine(models.Model):
    issue = models.ForeignKey(DepartmentIssue, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])


class PurchaseReturn(TenantModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    return_date = models.DateField(default=timezone.localdate)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    batch_no = models.CharField(max_length=80, blank=True)
    reason = models.TextField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
