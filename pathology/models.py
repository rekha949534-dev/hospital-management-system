
from django.db import models
from django.utils import timezone
from django.conf import settings


class LabProfile(models.Model):
    customer = models.OneToOneField(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_lab_profile"
    )

    lab_name = models.CharField(max_length=200)
    phone_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    logo = models.ImageField(
        upload_to="pathology/lab_logos/",
        blank=True,
        null=True
    )

    report_header = models.ImageField(
        upload_to="pathology/report_headers/",
        blank=True,
        null=True
    )

    report_footer = models.ImageField(
        upload_to="pathology/report_footers/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.lab_name


class TestCategory(models.Model):
    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_test_categories"
    )

    category_name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "category_name"],
                name="unique_pathology_category_per_customer"
            )
        ]

    def __str__(self):
        return self.category_name


class Doctor(models.Model):
    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_doctors"
    )

    doctor_name = models.CharField(max_length=150)
    qualification = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["doctor_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "doctor_name"],
                name="unique_pathology_doctor_per_customer"
            )
        ]

    def __str__(self):
        return self.doctor_name



class LabTest(models.Model):

    SAMPLE_TYPE_CHOICES = [
        ("Blood", "Blood"),
        ("Serum", "Serum"),
        ("Plasma", "Plasma"),
        ("Urine", "Urine"),
        ("Stool", "Stool"),
        ("CSF", "CSF"),
        ("Sputum", "Sputum"),
        ("Semen", "Semen"),
        ("Ascitic Fluid", "Ascitic Fluid"),
        ("Pleural Fluid", "Pleural Fluid"),
        ("Synovial Fluid", "Synovial Fluid"),
        ("Other", "Other"),
    ]

    TEST_TYPE_CHOICES = [
        ("SINGLE", "Single Test"),
        ("PROFILE", "Profile"),
    ]

    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_tests"
    )

    category = models.ForeignKey(
        TestCategory,
        on_delete=models.PROTECT,
        related_name="tests"
    )

    test_name = models.CharField(max_length=200)
    test_code = models.CharField(max_length=50, blank=True)

    sample_type = models.CharField(
        max_length=30,
        choices=SAMPLE_TYPE_CHOICES,
        default="Blood"
    )

    test_type = models.CharField(
        max_length=20,
        choices=TEST_TYPE_CHOICES,
        default="SINGLE"
    )

    test_method = models.CharField(max_length=200, blank=True)
    normal_values = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    conditions = models.TextField(blank=True)

    test_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    report_type = models.CharField(
        max_length=20,
        choices=[
            ("NUMERIC", "Numeric Finding"),
            ("TEXT", "Text Finding"),
        ],
        default="NUMERIC"
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["test_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "test_name"],
                name="unique_pathology_test_per_customer"
            )
        ]

    def __str__(self):
        return self.test_name



class TestParameter(models.Model):
    test = models.ForeignKey(
        LabTest,
        on_delete=models.CASCADE,
        related_name="parameters"
    )

    parameter_name = models.CharField(max_length=200)
    unit = models.CharField(max_length=50, blank=True)
    normal_range = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.parameter_name

# =====================================================
# PATHOLOGY PATIENT REGISTRATION
# =====================================================

class PathologyPatient(models.Model):

    TITLE_CHOICES = [
        ("Mr.", "Mr."),
        ("Mrs.", "Mrs."),
        ("Miss", "Miss"),
        ("Ms.", "Ms."),
        ("Baby Of", "Baby Of"),
        ("Child", "Child"),
    ]

    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    GUARDIAN_RELATION_CHOICES = [
        ("S/O", "S/O - Son Of"),
        ("D/O", "D/O - Daughter Of"),
        ("W/O", "W/O - Wife Of"),
        ("C/O", "C/O - Care Of"),
        ("Other", "Other"),
    ]

    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_patients"
    )
    hospital_patient = models.ForeignKey(
        "hospital.Patient",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pathology_patient_records"
    )
    patient_code = models.CharField(
        max_length=50,
        blank=True
    )

    title = models.CharField(
        max_length=20,
        choices=TITLE_CHOICES,
        default="Mr."
    )

    patient_name = models.CharField(max_length=200)

    guardian_relation = models.CharField(
        max_length=10,
        choices=GUARDIAN_RELATION_CHOICES,
        blank=True
    )

    guardian_name = models.CharField(
        max_length=200,
        blank=True
    )

    age = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    date_of_birth = models.DateField(
        null=True,
        blank=True
    )

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True
    )

    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    referred_doctor = models.ForeignKey(
        Doctor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pathology_referred_patients"
    )
    hospital_referred_doctor = models.ForeignKey(
    "hospital.Doctor",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="pathology_referred_patients"
)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.patient_name} ({self.phone})"


# =====================================================
# PATHOLOGY RECEIPT / BILL
# =====================================================

class PathologyReceipt(models.Model):

    PAYMENT_STATUS_CHOICES = [
        ("PAID", "Paid"),
        ("PARTIAL", "Partial"),
        ("DUE", "Due"),
    ]

    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_receipts"
    )

    patient = models.ForeignKey(
        PathologyPatient,
        on_delete=models.PROTECT,
        related_name="receipts"
    )

    receipt_no = models.CharField(max_length=50)

    receipt_date = models.DateTimeField(default=timezone.now)

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    discount = models.DecimalField(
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
        max_length=10,
        choices=PAYMENT_STATUS_CHOICES,
        default="DUE"
    )

    remarks = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pathology_created_receipts"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "receipt_no"],
                name="unique_pathology_receipt_per_customer"
            )
        ]

    @property
    def due_amount(self):
        return self.total_amount - self.discount - self.paid_amount

    def __str__(self):
        return self.receipt_no

# =====================================================
# RECEIPT TEST DETAILS
# =====================================================

class PathologyReceiptTest(models.Model):

    receipt = models.ForeignKey(
        PathologyReceipt,
        on_delete=models.CASCADE,
        related_name="receipt_tests"
    )

    test = models.ForeignKey(
        LabTest,
        on_delete=models.PROTECT,
        related_name="receipt_entries"
    )

    test_name = models.CharField(max_length=200)

    test_code = models.CharField(max_length=50, blank=True)

    test_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def save(self, *args, **kwargs):
        if self.test_id:
            if not self.test_name:
                self.test_name = self.test.test_name

            if not self.test_code:
                self.test_code = self.test.test_code

        super().save(*args, **kwargs)

    def __str__(self):
        return self.test_name


# =====================================================
# RECEIPT PAYMENT DETAILS
# =====================================================

class PathologyReceiptPayment(models.Model):

    PAYMENT_METHOD_CHOICES = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Other", "Other"),
    ]

    receipt = models.ForeignKey(
        PathologyReceipt,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHOD_CHOICES,
        default="Cash"
    )

    payment_date = models.DateTimeField(
        default=timezone.now
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True
    )

    remarks = models.CharField(
        max_length=250,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-id"]

    def __str__(self):
        return f"{self.receipt.receipt_no} - {self.amount}"

def pathology_header_upload_path(instance, filename):
    extension = filename.rsplit(".", 1)[-1].lower()
    return f"pahology_print/{instance.customer_id}/pathology1.{extension}"


def pathology_footer_upload_path(instance, filename):
    extension = filename.rsplit(".", 1)[-1].lower()
    return f"pahology_print/{instance.customer_id}/pathology2.{extension}"

def pathology_technician_signature_upload_path(instance, filename):
    return f"pathology_print/{instance.customer_id}/technician_signature/{filename}"


def pathology_authorized_signature_upload_path(instance, filename):
    return f"pathology_print/{instance.customer_id}/authorized_signature/{filename}"


class PathologyPrintSettings(models.Model):
    customer = models.OneToOneField(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="pathology_print_settings"
    )

    header_image = models.ImageField(
        upload_to=pathology_header_upload_path,
        blank=True,
        null=True
    )

    footer_image = models.ImageField(
        upload_to=pathology_footer_upload_path,
        blank=True,
        null=True
    )

    # Technician Details
    technician_name = models.CharField(
        max_length=150,
        default="Technician",
        blank=True
    )

    technician_signature = models.ImageField(
        upload_to=pathology_technician_signature_upload_path,
        blank=True,
        null=True
    )

    # Authorized Signatory Details
    authorized_signatory_name = models.CharField(
        max_length=150,
        default="Authorized Signatory",
        blank=True
    )

    authorized_signature = models.ImageField(
        upload_to=pathology_authorized_signature_upload_path,
        blank=True,
        null=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Pathology Print Settings"
        verbose_name_plural = "Pathology Print Settings"

    def __str__(self):
        return f"Pathology Print Settings - Customer {self.customer_id}"


# =====================================================
# PATHOLOGY REPORT RESULT / FINDINGS
# =====================================================

class PathologyReportResult(models.Model):

    receipt_test = models.ForeignKey(
        PathologyReceiptTest,
        on_delete=models.CASCADE,
        related_name="report_results"
    )

    parameter = models.ForeignKey(
        TestParameter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="report_results"
    )

    result_value = models.TextField(
        blank=True
    )

    remarks = models.TextField(
        blank=True
    )

    # True = Automatically Calculated
    # False = Manually Entered
    is_auto_calculated = models.BooleanField(
        default=False
    )

    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pathology_report_results"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        if self.parameter:
            return f"{self.receipt_test.test_name} - {self.parameter.parameter_name}"

        return f"{self.receipt_test.test_name} - {self.result_value[:40]}"
