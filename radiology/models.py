
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.core.exceptions import ValidationError
from decimal import Decimal

from accounts.models import Customer
from hospital.models import Patient, Doctor, OPDVisit, IPDAdmission


class RadiologyTest(models.Model):

    MODALITY_CHOICES = [
        ("XRAY", "X-Ray"),
        ("USG", "Ultrasound / USG"),
        ("CT", "CT Scan"),
        ("MRI", "MRI"),
        ("ECG", "ECG"),
        ("ECHO", "Echo"),
        ("MAMMO", "Mammography"),
        ("OTHER", "Other"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE,
        related_name="radiology_tests"
    )
    test_name = models.CharField(max_length=200)
    test_code = models.CharField(max_length=50)
    modality = models.CharField(max_length=20, choices=MODALITY_CHOICES)
    body_part = models.CharField(max_length=150, blank=True)
    department = models.CharField(max_length=150, blank=True)
    instructions = models.TextField(blank=True)
    preparation = models.TextField(blank=True)
    estimated_duration = models.PositiveIntegerField(default=15)
    charge = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    report_template = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["test_name"]
        unique_together = ("customer", "test_code")

    def __str__(self):
        return f"{self.test_name} ({self.test_code})"


class RadiologyBooking(models.Model):

    PRIORITY_CHOICES = [
        ("routine", "Routine"),
        ("urgent", "Urgent"),
        ("emergency", "Emergency"),
    ]

    STATUS_CHOICES = [
        ("requested", "Requested"),
        ("scheduled", "Scheduled"),
        ("arrived", "Arrived"),
        ("in_progress", "In Progress"),
        ("images_completed", "Images Completed"),
        ("report_pending", "Report Pending"),
        ("reported", "Reported"),
        ("verified", "Verified"),
        ("cancelled", "Cancelled"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE,
        related_name="radiology_bookings"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT,
        related_name="radiology_bookings"
    )
    test = models.ForeignKey(
        RadiologyTest, on_delete=models.PROTECT,
        related_name="bookings"
    )
    opd_visit = models.ForeignKey(
        OPDVisit, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    ipd_admission = models.ForeignKey(
        IPDAdmission, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    referring_doctor = models.ForeignKey(
        Doctor, on_delete=models.SET_NULL,
        null=True, blank=True
    )

    clinical_indication = models.TextField(blank=True)
    priority = models.CharField(
        max_length=20, choices=PRIORITY_CHOICES,
        default="routine"
    )
    booking_date = models.DateField(default=timezone.localdate)
    appointment_slot = models.CharField(max_length=100, blank=True)

    status = models.CharField(
        max_length=30, choices=STATUS_CHOICES,
        default="requested"
    )

    technician_name = models.CharField(max_length=150, blank=True)
    room_equipment = models.CharField(max_length=150, blank=True)
    scan_started_at = models.DateTimeField(null=True, blank=True)
    scan_completed_at = models.DateTimeField(null=True, blank=True)
    operational_notes = models.TextField(blank=True)

    # Procedure-specific screening notes.
    # Record only information required by the selected procedure.
    safety_screening = models.TextField(blank=True)

    repeat_of = models.ForeignKey(
        "self", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="repeat_scans"
    )
    repeat_reason = models.TextField(blank=True)

    charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    receipt_number = models.CharField(max_length=50, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-booking_date", "-id"]

    def clean(self):
        if self.patient_id and self.customer_id:
            if self.patient.customer_id != self.customer_id:
                raise ValidationError("Patient does not belong to this hospital.")

        if self.test_id and self.customer_id:
            if self.test.customer_id != self.customer_id:
                raise ValidationError("Test does not belong to this hospital.")

        if self.opd_visit_id:
            if self.opd_visit.customer_id != self.customer_id:
                raise ValidationError("OPD visit does not belong to this hospital.")
            if self.opd_visit.patient_id != self.patient_id:
                raise ValidationError("OPD visit patient does not match.")

        if self.ipd_admission_id:
            if self.ipd_admission.customer_id != self.customer_id:
                raise ValidationError("IPD admission does not belong to this hospital.")
            if self.ipd_admission.patient_id != self.patient_id:
                raise ValidationError("IPD admission patient does not match.")

        if self.referring_doctor_id:
            if self.referring_doctor.customer_id != self.customer_id:
                raise ValidationError("Doctor does not belong to this hospital.")

        if self.discount > self.charge:
            raise ValidationError("Discount cannot exceed the charge.")

    @property
    def total_paid(self):
        return sum(
            self.payments.values_list("amount", flat=True),
            Decimal("0.00")
        )

    @property
    def paid_amount(self):
        # Backward-compatible alias used by older templates.
        return self.total_paid

    @property
    def net_amount(self):
        return max(self.charge - self.discount, Decimal("0.00"))

    @property
    def due_amount(self):
        return max(self.net_amount - self.total_paid, Decimal("0.00"))

    @property
    def selected_tests(self):
        items = list(self.booking_tests.select_related("test").all())
        if items:
            return items
        # Compatibility for bookings created before multi-test support.
        return []

    def __str__(self):
        return f"{self.patient} - {self.test}"



class RadiologyBookingTest(models.Model):
    STATUS_CHOICES = RadiologyBooking.STATUS_CHOICES

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="radiology_booking_tests"
    )

    booking = models.ForeignKey(
        RadiologyBooking,
        on_delete=models.CASCADE,
        related_name="booking_tests"
    )

    test = models.ForeignKey(
        RadiologyTest,
        on_delete=models.PROTECT,
        related_name="booking_test_items"
    )

    charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    # Individual Test Work Status
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="requested"
    )

    # Individual Technician Assignment
    technician_name = models.CharField(
        max_length=150,
        blank=True
    )

    # Individual Room / Equipment Assignment
    room_equipment = models.CharField(
        max_length=150,
        blank=True
    )

    # Individual Operational Notes
    operational_notes = models.TextField(blank=True)

    scan_started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    scan_completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        unique_together = ("booking", "test")

    def clean(self):
        if self.booking_id and self.customer_id:
            if self.booking.customer_id != self.customer_id:
                raise ValidationError(
                    "Booking does not belong to this hospital."
                )

        if self.test_id and self.customer_id:
            if self.test.customer_id != self.customer_id:
                raise ValidationError(
                    "Test does not belong to this hospital."
                )

    def __str__(self):
        return f"{self.booking} - {self.test}"



class RadiologyPayment(models.Model):

    METHOD_CHOICES = [
        ("cash", "Cash"),
        ("upi", "UPI"),
        ("card", "Card"),
        ("bank", "Bank Transfer"),
        ("other", "Other"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    booking = models.ForeignKey(
        RadiologyBooking, on_delete=models.CASCADE,
        related_name="payments"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(
        max_length=20, choices=METHOD_CHOICES, default="cash"
    )
    receipt_number = models.CharField(max_length=50, unique=True)
    transaction_id = models.CharField(max_length=100, blank=True)
    remarks = models.CharField(max_length=250, blank=True)
    payment_date = models.DateTimeField(default=timezone.now)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )

    class Meta:
        ordering = ["-payment_date"]


class RadiologyImageReference(models.Model):

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    booking = models.ForeignKey(
        RadiologyBooking, on_delete=models.CASCADE,
        related_name="image_references"
    )
    image_file = models.FileField(
        upload_to="radiology/studies/", blank=True, null=True
    )
    dicom_pacs_reference = models.CharField(max_length=500, blank=True)
    description = models.CharField(max_length=250, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.booking_id and self.customer_id:
            if self.booking.customer_id != self.customer_id:
                raise ValidationError("Booking does not belong to this hospital.")

        if not self.image_file and not self.dicom_pacs_reference:
            raise ValidationError(
                "Upload a file or enter a DICOM/PACS reference."
            )


class RadiologyReport(models.Model):

    REPORT_STATUS = [
        ("draft", "Draft"),
        ("final", "Finalized"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    booking = models.ForeignKey(
        RadiologyBooking, on_delete=models.CASCADE,
        related_name="reports"
    )
    booking_test = models.ForeignKey(
        RadiologyBookingTest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports"
    )
    version = models.PositiveIntegerField(default=1)
    clinical_details = models.TextField(blank=True)
    technique = models.TextField(blank=True)
    findings = models.TextField(blank=True)
    impression = models.TextField(blank=True)
    recommendation = models.TextField(blank=True)

    status = models.CharField(
        max_length=20, choices=REPORT_STATUS, default="draft"
    )
    radiologist = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="radiology_drafts"
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="radiology_verified_reports"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-version"]
        unique_together = ("booking", "booking_test", "version")

    def clean(self):
        if self.booking_test_id:
            if self.booking_test.booking_id != self.booking_id:
                raise ValidationError(
                    "Selected test does not belong to this booking."
                )
            if self.booking_test.customer_id != self.customer_id:
                raise ValidationError(
                    "Selected test does not belong to this hospital."
                )


class RadiologyAuditLog(models.Model):

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    booking = models.ForeignKey(
        RadiologyBooking, on_delete=models.CASCADE,
        related_name="audit_logs"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    action = models.CharField(max_length=100)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} - {self.booking_id}"
