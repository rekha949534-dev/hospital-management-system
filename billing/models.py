
from decimal import Decimal

from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone

from accounts.models import Customer


class IPDCharge(models.Model):

    CHARGE_TYPES = [
        ("ROOM", "Room / Bed Charges"),
        ("DOCTOR", "Doctor Visit Charges"),
        ("NURSING", "Nursing Charges"),
        ("PROCEDURE", "Procedure Charges"),
        ("MEDICINE", "Medicine Charges"),
        ("INVESTIGATION", "Investigation Charges"),
        ("CONSUMABLE", "Consumables Charges"),
        ("OTHER", "Other Charges"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_ipd_charges"
    )

    admission = models.ForeignKey(
        "hospital.IPDAdmission",
        on_delete=models.PROTECT,
        related_name="billing_charges"
    )

    charge_type = models.CharField(
        max_length=20,
        choices=CHARGE_TYPES,
        default="OTHER"
    )

    description = models.CharField(max_length=250)

    charge_date = models.DateField(
        default=timezone.localdate
    )

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    hospital_bill = models.ForeignKey(
        "hospital.Bill",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ipd_charges"
    )

    is_billed = models.BooleanField(default=False)

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_ipd_billing_charges"
    )

    class Meta:
        ordering = ["-charge_date", "-created_at"]

    def save(self, *args, **kwargs):
        self.amount = self.quantity * self.rate

        if self.admission_id:
            self.customer_id = self.admission.customer_id

        if self.hospital_bill_id:
            self.is_billed = True

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.admission.admission_number} - {self.description}"


class BloodBankCharge(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_bloodbank_charges"
    )

    blood_issue = models.OneToOneField(
        "bloodbank.BloodIssue",
        on_delete=models.PROTECT,
        related_name="billing_charge"
    )

    patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bloodbank_billing_charges"
    )

    description = models.CharField(
        max_length=250,
        default="Blood / Blood Component Issue"
    )

    charge_date = models.DateField(
        default=timezone.localdate
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    hospital_bill = models.ForeignKey(
        "hospital.Bill",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bloodbank_charges"
    )

    is_billed = models.BooleanField(default=False)

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_bloodbank_billing_charges"
    )

    class Meta:
        ordering = ["-charge_date", "-created_at"]

    def save(self, *args, **kwargs):
        if self.blood_issue_id:
            self.customer_id = self.blood_issue.customer_id

        if self.hospital_bill_id:
            self.is_billed = True

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Blood Bank Charge - {self.pk}"

class PharmacySale(models.Model):

    PAYMENT_STATUS = [
        ("DUE", "Due"),
        ("PARTIAL", "Partial"),
        ("PAID", "Paid"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_pharmacy_sales"
    )

    patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.PROTECT,
        related_name="pharmacy_sales"
    )

    invoice_number = models.CharField(max_length=40, blank=True)

    sale_date = models.DateField(default=timezone.localdate)

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS,
        default="DUE"
    )

    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_pharmacy_sales"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "invoice_number"],
                name="unique_pharmacy_invoice_per_customer"
            )
        ]

    @property
    def due_amount(self):
        return self.total_amount - self.paid_amount

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            prefix = f"PH-{self.sale_date.strftime('%m%y')}-"

            last_sale = PharmacySale.objects.filter(
                customer=self.customer,
                invoice_number__startswith=prefix
            ).order_by("-invoice_number").first()

            serial = (
                int(last_sale.invoice_number.split("-")[-1]) + 1
                if last_sale else 1
            )

            self.invoice_number = f"{prefix}{serial:04d}"

        self.total_amount = self.subtotal - self.discount

        if self.paid_amount <= 0:
            self.payment_status = "DUE"
        elif self.paid_amount < self.total_amount:
            self.payment_status = "PARTIAL"
        else:
            self.payment_status = "PAID"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.invoice_number


class PharmacySaleItem(models.Model):

    sale = models.ForeignKey(
        PharmacySale,
        on_delete=models.CASCADE,
        related_name="items"
    )

    item = models.ForeignKey(
        "inventory.Item",
        on_delete=models.PROTECT,
        related_name="pharmacy_sale_items"
    )

    description = models.CharField(max_length=250)

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    def save(self, *args, **kwargs):
        self.amount = self.quantity * self.rate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.description


class HospitalExpense(models.Model):

    EXPENSE_CATEGORIES = [
        ("SALARY", "Staff Salary"),
        ("ELECTRICITY", "Electricity"),
        ("WATER", "Water"),
        ("RENT", "Rent"),
        ("MAINTENANCE", "Maintenance"),
        ("MEDICAL", "Medical Supplies"),
        ("OFFICE", "Office Expenses"),
        ("FOOD", "Food / Kitchen"),
        ("TRANSPORT", "Transport"),
        ("OTHER", "Other"),
    ]

    PAYMENT_METHODS = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Cheque", "Cheque"),
        ("Other", "Other"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_expenses"
    )

    expense_number = models.CharField(max_length=40, blank=True)

    expense_date = models.DateField(default=timezone.localdate)

    category = models.CharField(
        max_length=20,
        choices=EXPENSE_CATEGORIES,
        default="OTHER"
    )

    description = models.CharField(max_length=250)

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHODS,
        default="Cash"
    )

    reference_number = models.CharField(max_length=100, blank=True)

    paid_to = models.CharField(max_length=200, blank=True)

    remarks = models.TextField(blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_hospital_expenses"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "expense_number"],
                name="unique_expense_number_per_customer"
            )
        ]

    def save(self, *args, **kwargs):
        if not self.expense_number:
            prefix = f"EXP-{self.expense_date.strftime('%m%y')}-"

            last_expense = HospitalExpense.objects.filter(
                customer=self.customer,
                expense_number__startswith=prefix
            ).order_by("-expense_number").first()

            serial = (
                int(last_expense.expense_number.split("-")[-1]) + 1
                if last_expense else 1
            )

            self.expense_number = f"{prefix}{serial:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.expense_number

class PharmacySalePayment(models.Model):

    PAYMENT_METHODS = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Cheque", "Cheque"),
        ("Other", "Other"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_pharmacy_payments"
    )

    sale = models.ForeignKey(
        PharmacySale,
        on_delete=models.PROTECT,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHODS,
        default="Cash"
    )

    payment_date = models.DateTimeField(default=timezone.now)

    transaction_id = models.CharField(max_length=100, blank=True)

    remarks = models.TextField(blank=True)

    received_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_pharmacy_payments"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def save(self, *args, **kwargs):
        if self.sale_id:
            self.customer_id = self.sale.customer_id

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.sale.invoice_number} - {self.amount}"



class BillingDiscount(models.Model):

    DISCOUNT_TYPES = [
        ("FIXED", "Fixed Amount"),
        ("PERCENT", "Percentage"),
    ]

    DISCOUNT_STATUS = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_discounts"
    )

    discount_number = models.CharField(max_length=40, blank=True)

    # Original bill reference
    source_module = models.CharField(max_length=30)

    source_bill_id = models.PositiveBigIntegerField()

    patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="billing_discounts"
    )

    discount_type = models.CharField(
        max_length=20,
        choices=DISCOUNT_TYPES,
        default="FIXED"
    )

    discount_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=DISCOUNT_STATUS,
        default="PENDING"
    )

    approved_by = models.ForeignKey(
    "accounts.User",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="approved_billing_discounts"
)

    approved_at = models.DateTimeField(
    null=True,
    blank=True
)

    created_by = models.ForeignKey(
    "accounts.User",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="created_billing_discounts"
)
    approved_at = models.DateTimeField(
    null=True,
    blank=True
)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_billing_discounts"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "discount_number"],
                name="unique_billing_discount_number_per_customer"
            )
        ]

    def save(self, *args, **kwargs):
        if not self.discount_number:
            prefix = f"DISC-{timezone.localdate().strftime('%m%y')}-"

            last_discount = BillingDiscount.objects.filter(
                customer=self.customer,
                discount_number__startswith=prefix
            ).order_by("-discount_number").first()

            serial = (
                int(last_discount.discount_number.split("-")[-1]) + 1
                if last_discount else 1
            )

            self.discount_number = f"{prefix}{serial:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.discount_number

class BillingRefund(models.Model):

    REFUND_METHODS = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Cheque", "Cheque"),
        ("Other", "Other"),
    ]

    REFUND_STATUS = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("COMPLETED", "Completed"),
        ("REJECTED", "Rejected"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_refunds",
    )

    source_module = models.CharField(
        max_length=30,
    )

    source_bill_id = models.PositiveBigIntegerField()

    patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="billing_refunds",
    )

    refund_date = models.DateField()

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Refund Completed At",
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    refund_method = models.CharField(
        max_length=30,
        choices=REFUND_METHODS,
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=15,
        choices=REFUND_STATUS,
        default="PENDING",
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True,
    )

    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_billing_refunds",
    )

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_billing_refunds",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-refund_date", "-id"]
        verbose_name = "Billing Refund"
        verbose_name_plural = "Billing Refunds"

    def __str__(self):
        return f"Refund #{self.pk} - {self.amount}"


class AdditionalServiceCharge(models.Model):

    SERVICE_TYPES = [
        ("EMERGENCY", "Emergency"),
        ("OTHER", "Other Services"),
    ]

    PAYMENT_STATUS = [
        ("DUE", "Due"),
        ("PARTIAL", "Partial"),
        ("PAID", "Paid"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_additional_services",
    )

    patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="additional_service_charges",
    )

    service_type = models.CharField(
        max_length=20,
        choices=SERVICE_TYPES,
    )

    bill_number = models.CharField(max_length=50, blank=True)

    description = models.CharField(max_length=250)

    service_date = models.DateField(default=timezone.localdate)

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    payment_status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS,
        default="DUE",
    )

    remarks = models.TextField(blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_additional_service_charges",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-service_date", "-created_at"]

    def save(self, *args, **kwargs):

        self.amount = Decimal(str(self.amount or 0))
        self.paid_amount = Decimal(str(self.paid_amount or 0))

        if self.paid_amount >= self.amount:
            self.payment_status = "PAID"
        elif self.paid_amount > 0:
            self.payment_status = "PARTIAL"
        else:
            self.payment_status = "DUE"

        super().save(*args, **kwargs)

    @property
    def due_amount(self):
        return self.amount - self.paid_amount


class BillingSourcePayment(models.Model):

    SOURCE_TYPES = [
        ("ipd", "IPD"),
        ("bloodbank", "Blood Bank"),
        ("emergency", "Emergency"),
        ("other", "Other Services"),
    ]

    PAYMENT_METHODS = [
        ("cash", "Cash"),
        ("upi", "UPI"),
        ("card", "Card"),
        ("bank", "Bank Transfer"),
        ("cheque", "Cheque"),
        ("other", "Other"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="billing_source_payments",
    )

    source_module = models.CharField(
        max_length=20,
        choices=SOURCE_TYPES,
    )

    source_id = models.PositiveBigIntegerField()

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS,
    )

    payment_date = models.DateTimeField(default=timezone.now)

    transaction_id = models.CharField(max_length=100, blank=True)

    remarks = models.TextField(blank=True)

    received_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_billing_source_payments",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def __str__(self):
        return f"{self.source_module} - {self.source_id} - {self.amount}"
