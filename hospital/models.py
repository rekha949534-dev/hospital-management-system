
from django.db import models
from accounts.models import Customer
from django.utils import timezone
from django.core.validators import FileExtensionValidator

class Doctor(models.Model):

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="doctors"
    )

    doctor_name = models.CharField(max_length=200)
    qualification = models.CharField(max_length=200)
    specialization = models.CharField(max_length=200, blank=True)

    registration_number = models.CharField(
        max_length=100,
        blank=True
    )

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True
    )

    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)

    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    address = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["doctor_name"]

    def __str__(self):
        return self.doctor_name

class Patient(models.Model):

    TITLE_CHOICES = [
        ("Mr.", "Mr."),
        ("Mrs.", "Mrs."),
        ("Miss", "Miss"),
        ("Ms.", "Ms."),
        ("Master", "Master"),
        ("Baby Of", "Baby Of"),
    ]

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]

    BLOOD_GROUP_CHOICES = [
        ("", "Unknown"),
        ("A+", "A+"),
        ("A-", "A-"),
        ("B+", "B+"),
        ("B-", "B-"),
        ("O+", "O+"),
        ("O-", "O-"),
        ("AB+", "AB+"),
        ("AB-", "AB-"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="patients"
    )
    referred_doctor = models.ForeignKey(
         Doctor,
         on_delete=models.SET_NULL,
         null=True,
         blank=True,
         related_name="referred_patients"
    )
    patient_code = models.CharField(max_length=30, blank=True)

    title = models.CharField(
        max_length=20,
        choices=TITLE_CHOICES,
        default="Mr."
    )

    patient_name = models.CharField(max_length=200)
    date_of_birth = models.DateField(null=True, blank=True)
    age = models.PositiveSmallIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    GUARDIAN_RELATION_CHOICES = [
        ("S/O", "S/O - Son Of"),
        ("D/O", "D/O - Daughter Of"),
        ("W/O", "W/O - Wife Of"),
        ("C/O", "C/O - Care Of"),
        ("Other", "Other"),
    ]

    guardian_relation = models.CharField(
        max_length=10,
        choices=GUARDIAN_RELATION_CHOICES,
        blank=True
    )

    guardian_name = models.CharField(
        max_length=200,
        blank=True
    )

    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    blood_group = models.CharField(
        max_length=5,
        choices=BLOOD_GROUP_CHOICES,
        blank=True
    )

    emergency_contact = models.CharField(max_length=20, blank=True)
    allergies = models.TextField(blank=True)
    medical_history = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "patient_code"],
                name="unique_patient_code_per_customer"
            )
        ]
    def save(self, *args, **kwargs):
        if not self.patient_code:
            super().save(*args, **kwargs)
            self.patient_code = f"PAT-{self.customer_id}-{self.pk:06d}"
            return super().save(update_fields=["patient_code"])

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patient_code} - {self.patient_name}"

class OPDVisit(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="opd_visits"
    )

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="opd_visits"
    )

    opd_number = models.CharField(
        max_length=30,
        blank=True
    )

    visit_date = models.DateField(default=timezone.localdate)

    chief_complaint = models.TextField(blank=True)

    symptoms = models.TextField(blank=True)

    diagnosis = models.TextField(blank=True)

    treatment = models.TextField(blank=True)

    advice = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "opd_number"],
                name="unique_opd_number_per_customer"
            )
        ]

    def save(self, *args, **kwargs):

        if not self.opd_number:
            month_year = self.visit_date.strftime("%m%y")
            prefix = f"OPD-{month_year}-"

            last_visit = OPDVisit.objects.filter(
                customer=self.customer,
                opd_number__startswith=prefix
            ).order_by("-opd_number").first()

            if last_visit:
                last_number = int(last_visit.opd_number.split("-")[-1])
                serial_number = last_number + 1
            else:
                serial_number = 1

            self.opd_number = f"{prefix}{serial_number:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.opd_number
def patient_header_upload_path(instance, filename):
    return f"hospital_print/{instance.customer_id}/header/{filename}"


def patient_footer_upload_path(instance, filename):
    return f"hospital_print/{instance.customer_id}/footer/{filename}"

def patient_header_upload_path(instance, filename):
    return f"hospital_print/{instance.customer_id}/header/{filename}"


def patient_footer_upload_path(instance, filename):
    return f"hospital_print/{instance.customer_id}/footer/{filename}"


class PatientPrintSettings(models.Model):

    customer = models.OneToOneField(
        Customer,
        on_delete=models.CASCADE,
        related_name="patient_print_settings"
    )

    header_image = models.ImageField(
        upload_to=patient_header_upload_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    footer_image = models.ImageField(
        upload_to=patient_footer_upload_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Print Settings - {self.customer.customer_name}"
    
def hospital_logo_upload_path(instance, filename):
    return f"hospital_profile/{instance.customer_id}/logo/{filename}"

def radiology_header_upload_path(instance, filename):
    return f"radiology_print/{instance.customer_id}/header/{filename}"


def radiology_footer_upload_path(instance, filename):
    return f"radiology_print/{instance.customer_id}/footer/{filename}"


def radiology_radiologist_signature_path(instance, filename):
    return f"radiology_print/{instance.customer_id}/signatures/radiologist/{filename}"


def radiology_verifier_signature_path(instance, filename):
    return f"radiology_print/{instance.customer_id}/signatures/verifier/{filename}"


class RadiologyPrintSettings(models.Model):

    customer = models.OneToOneField(
        Customer,
        on_delete=models.CASCADE,
        related_name="radiology_print_settings"
    )

    # Report Header and Footer
    header_image = models.ImageField(
        upload_to=radiology_header_upload_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    footer_image = models.ImageField(
        upload_to=radiology_footer_upload_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    # Reporting Radiologist
    reporting_radiologist_name = models.CharField(
        max_length=200,
        blank=True
    )

    reporting_radiologist_signature = models.ImageField(
        upload_to=radiology_radiologist_signature_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    # Verified By
    verified_by_name = models.CharField(
        max_length=200,
        blank=True
    )

    verified_by_signature = models.ImageField(
        upload_to=radiology_verifier_signature_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Radiology Print Settings - {self.customer.customer_name}"



class HospitalProfile(models.Model):

    customer = models.OneToOneField(
        Customer,
        on_delete=models.CASCADE,
        related_name="hospital_profile"
    )

    hospital_name = models.CharField(max_length=200)

    address = models.TextField(blank=True)

    phone = models.CharField(max_length=20, blank=True)

    email = models.EmailField(blank=True)

    logo = models.ImageField(
        upload_to=hospital_logo_upload_path,
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "bmp"]
            )
        ]
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.hospital_name

class Bill(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="hospital_bills"
    )

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="bills"
    )

    opd_visit = models.ForeignKey(
        OPDVisit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bills"
    )

    bill_number = models.CharField(max_length=30, blank=True)

    bill_date = models.DateField(default=timezone.localdate)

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

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "bill_number"],
                name="unique_hospital_bill_number"
            )
        ]

    def save(self, *args, **kwargs):

        if not self.bill_number:
            month_year = self.bill_date.strftime("%m%y")
            prefix = f"BILL-{month_year}-"

            last_bill = Bill.objects.filter(
                customer=self.customer,
                bill_number__startswith=prefix
            ).order_by("-bill_number").first()

            if last_bill:
                last_number = int(last_bill.bill_number.split("-")[-1])
                serial_number = last_number + 1
            else:
                serial_number = 1

            self.bill_number = f"{prefix}{serial_number:04d}"

        super().save(*args, **kwargs)

    @property
    def paid_amount(self):
        return self.payments.aggregate(
            total=models.Sum("amount")
        )["total"] or 0

    @property
    def due_amount(self):
        return self.total_amount - self.paid_amount

    def __str__(self):
        return self.bill_number


class BillItem(models.Model):

    bill = models.ForeignKey(
        Bill,
        on_delete=models.CASCADE,
        related_name="items"
    )

    description = models.CharField(max_length=250)

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=1
    )

    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    def save(self, *args, **kwargs):
        self.amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return self.description


class Payment(models.Model):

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
        related_name="hospital_payments"
    )

    bill = models.ForeignKey(
        Bill,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHODS,
        default="Cash"
    )

    payment_date = models.DateTimeField(default=timezone.now)

    transaction_id = models.CharField(
        max_length=100,
        blank=True
    )

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.bill_id:
            self.customer_id = self.bill.customer_id

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.bill.bill_number} - {self.amount}"

class Room(models.Model):

    ROOM_TYPES = [
        ("General", "General"),
        ("Semi Private", "Semi Private"),
        ("Private", "Private"),
        ("Deluxe", "Deluxe"),
        ("ICU", "ICU"),
        ("Emergency", "Emergency"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="hospital_rooms"
    )

    room_number = models.CharField(max_length=30)

    room_type = models.CharField(
        max_length=30,
        choices=ROOM_TYPES,
        default="General"
    )

    floor = models.CharField(max_length=30, blank=True)

    daily_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["room_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "room_number"],
                name="unique_hospital_room_number"
            )
        ]

    def __str__(self):
        return f"{self.room_number} - {self.room_type}"


class Bed(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="hospital_beds"
    )

    room = models.ForeignKey(
        Room,
        on_delete=models.CASCADE,
        related_name="beds"
    )

    bed_number = models.CharField(max_length=30)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["room__room_number", "bed_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "room", "bed_number"],
                name="unique_hospital_bed_number"
            )
        ]

    def __str__(self):
        return f"{self.room.room_number} - Bed {self.bed_number}"

    @property
    def is_occupied(self):
        return self.ipd_admissions.filter(status="Admitted").exists()


class IPDAdmission(models.Model):

    STATUS_CHOICES = [
        ("Admitted", "Admitted"),
        ("Discharged", "Discharged"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="ipd_admissions"
    )

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="ipd_admissions"
    )

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ipd_admissions"
    )

    bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="ipd_admissions"
    )

    admission_number = models.CharField(
        max_length=30,
        blank=True
    )

    admission_date = models.DateTimeField(
        default=timezone.now
    )

    admission_reason = models.TextField(blank=True)

    diagnosis = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Admitted"
    )

    discharge_date = models.DateTimeField(
        null=True,
        blank=True
    )

    discharge_summary = models.TextField(blank=True)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-admission_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "admission_number"],
                name="unique_ipd_admission_number"
            ),
            models.UniqueConstraint(
                fields=["customer", "bed"],
                condition=models.Q(status="Admitted"),
                name="unique_active_ipd_bed"
            ),
            models.UniqueConstraint(
                fields=["customer", "patient"],
                condition=models.Q(status="Admitted"),
                name="unique_active_ipd_patient"
            ),
        ]

    def save(self, *args, **kwargs):

        if not self.admission_number:
            month_year = timezone.localtime(
                self.admission_date
            ).strftime("%m%y")

            prefix = f"IPD-{month_year}-"

            last_admission = IPDAdmission.objects.filter(
                customer=self.customer,
                admission_number__startswith=prefix
            ).order_by("-admission_number").first()

            if last_admission:
                last_number = int(
                    last_admission.admission_number.split("-")[-1]
                )
                serial_number = last_number + 1
            else:
                serial_number = 1

            self.admission_number = (
                f"{prefix}{serial_number:04d}"
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.admission_number

class IPDBedTransfer(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="ipd_bed_transfers"
    )

    admission = models.ForeignKey(
        IPDAdmission,
        on_delete=models.PROTECT,
        related_name="bed_transfers"
    )

    old_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="outgoing_ipd_transfers"
    )

    new_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="incoming_ipd_transfers"
    )

    transfer_date = models.DateTimeField(
        default=timezone.now
    )

    reason = models.TextField()

    transferred_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ipd_bed_transfers"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-transfer_date"]

    def __str__(self):
        return (
            f"{self.admission.admission_number}: "
            f"{self.old_bed} to {self.new_bed}"
        )
from django.core.exceptions import ValidationError
from datetime import datetime, timedelta


class Appointment(models.Model):

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("CONFIRMED", "Confirmed"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
        ("NO_SHOW", "No Show"),
    ]

    customer = models.ForeignKey(
        "accounts.Customer",
        on_delete=models.CASCADE,
        related_name="hospital_appointments"
    )

    appointment_number = models.CharField(
        max_length=40,
        blank=True
    )

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="appointments"
    )

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        related_name="appointments"
    )

    appointment_date = models.DateField()
    appointment_time = models.TimeField()

    duration_minutes = models.PositiveIntegerField(default=15)

    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PENDING"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["appointment_date", "appointment_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "appointment_number"],
                condition=~models.Q(appointment_number=""),
                name="unique_customer_appointment_number"
            )
        ]

    def __str__(self):
        return self.appointment_number or f"Appointment {self.pk}"

    def clean(self):
        super().clean()

        if self.customer_id and self.patient_id:
            if self.patient.customer_id != self.customer_id:
                raise ValidationError({
                    "patient": "Selected patient does not belong to this hospital."
                })

        if self.customer_id and self.doctor_id:
            if self.doctor.customer_id != self.customer_id:
                raise ValidationError({
                    "doctor": "Selected doctor does not belong to this hospital."
                })

        if (
            self.customer_id
            and self.doctor_id
            and self.appointment_date
            and self.appointment_time
            and self.duration_minutes
            and self.status != "CANCELLED"
        ):
            start = datetime.combine(
                self.appointment_date,
                self.appointment_time
            )
            end = start + timedelta(minutes=self.duration_minutes)

            existing_appointments = Appointment.objects.filter(
                customer_id=self.customer_id,
                doctor_id=self.doctor_id,
                appointment_date=self.appointment_date
               ).exclude(
              status__in=["CANCELLED", "COMPLETED", "NO_SHOW"]
           )
            if self.pk:
                existing_appointments = existing_appointments.exclude(pk=self.pk)

            for existing in existing_appointments:
                existing_start = datetime.combine(
                    existing.appointment_date,
                    existing.appointment_time
                )
                existing_end = existing_start + timedelta(
                    minutes=existing.duration_minutes
                )

                if start < existing_end and end > existing_start:
                    raise ValidationError(
                        "This doctor already has an appointment during the selected time."
                    )

    def save(self, *args, **kwargs):
        if not self.pk:
            super().save(*args, **kwargs)

        if not self.appointment_number:
            self.appointment_number = (
                f"APT-{self.customer_id}-{self.pk:06d}"
            )

        super().save(*args, **kwargs)