
from django.db import models
from django.conf import settings
from django.utils import timezone
from accounts.models import Customer
from django.core.exceptions import ValidationError
from decimal import Decimal

class Donor(models.Model):

    TITLE_CHOICES = [
        ("Mr.", "Mr."),
        ("Mrs.", "Mrs."),
        ("Miss", "Miss"),
        ("Ms.", "Ms."),
    ]

    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    BLOOD_GROUP_CHOICES = [
        ("A+", "A+"),
        ("A-", "A-"),
        ("B+", "B+"),
        ("B-", "B-"),
        ("O+", "O+"),
        ("O-", "O-"),
        ("AB+", "AB+"),
        ("AB-", "AB-"),
        ("Unknown", "Unknown"),
    ]

    # Hospital / Customer
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="bloodbank_donors"
    )

    # Donor Identification
    donor_code = models.CharField(
        max_length=30,
        blank=True,
        editable=False
    )

    title = models.CharField(
        max_length=10,
        choices=TITLE_CHOICES,
        blank=True
    )

    donor_name = models.CharField(max_length=150)

    guardian_name = models.CharField(
        max_length=150,
        blank=True
    )

    date_of_birth = models.DateField(
        null=True,
        blank=True
    )

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES
    )

    blood_group = models.CharField(
        max_length=10,
        choices=BLOOD_GROUP_CHOICES,
        default="Unknown"
    )

    # Aadhaar Privacy
    aadhaar_last4 = models.CharField(
        max_length=4,
        blank=True
    )

    # Contact Details
    phone = models.CharField(max_length=20)

    email = models.EmailField(
        blank=True,
        null=True
    )

    address = models.TextField(blank=True)

    city = models.CharField(
        max_length=100,
        blank=True
    )

    state = models.CharField(
        max_length=100,
        blank=True
    )

    pincode = models.CharField(
        max_length=10,
        blank=True
    )

    # Emergency Contact
    emergency_contact_name = models.CharField(
        max_length=150,
        blank=True
    )

    emergency_contact_phone = models.CharField(
        max_length=20,
        blank=True
    )

    # Registration Details
    registration_date = models.DateField(
        default=timezone.localdate
    )

    consent_to_contact = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)

    remarks = models.TextField(blank=True)

    # Donor Health Questionnaire Answers
    health_questionnaire = models.JSONField(
        default=dict,
        blank=True
    )

    # Previous Donation Details
    previous_donation = models.BooleanField(
        null=True,
        blank=True
    )

    last_donation_date = models.DateField(
        null=True,
        blank=True
    )

    last_donation_place = models.CharField(
        max_length=200,
        blank=True
    )

    # User and Timestamps
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bloodbank_donors_created"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]

        constraints = [
            models.UniqueConstraint(
                fields=["customer", "donor_code"],
                name="unique_customer_donor_code"
            )
        ]

    def save(self, *args, **kwargs):

        if not self.donor_code:

            registration_date = (
                self.registration_date or timezone.localdate()
            )

            date_code = registration_date.strftime("%Y%m%d")
            prefix = f"BD-{date_code}-"

            last_donor = (
                Donor.objects.filter(
                    customer=self.customer,
                    donor_code__startswith=prefix
                )
                .order_by("-donor_code")
                .first()
            )

            if last_donor:
                last_number = int(
                    last_donor.donor_code.split("-")[-1]
                )
                next_number = last_number + 1
            else:
                next_number = 1

            self.donor_code = f"{prefix}{next_number:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.donor_code} - {self.donor_name}"

class BloodCollection(models.Model):

    COMPONENT_CHOICES = [
        ("Whole Blood", "Whole Blood"),
        ("PRBC", "PRBC"),
        ("Platelets", "Platelets"),
        ("FFP", "FFP"),
        ("Other", "Other"),
    ]

    STATUS_CHOICES = [
        ("Quarantine", "Quarantine"),
        ("Available", "Available"),
        ("Rejected", "Rejected"),
        ("Issued", "Issued"),
        ("Expired", "Expired"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT,
        related_name="bloodbank_collections"
    )
    donor = models.ForeignKey(
        Donor, on_delete=models.PROTECT,
        related_name="blood_collections"
    )
    collection_no = models.CharField(max_length=30, editable=False)
    bag_no = models.CharField(max_length=50)
    component = models.CharField(
        max_length=30, choices=COMPONENT_CHOICES,
        default="Whole Blood"
    )
    volume_ml = models.PositiveIntegerField(default=450)
    collection_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES,
        default="Quarantine"
    )
    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="blood_collections_done"
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "collection_no"],
                name="unique_customer_collection_no"
            ),
            models.UniqueConstraint(
                fields=["customer", "bag_no"],
                name="unique_customer_bag_no"
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.collection_no:
            prefix = f"BC-{self.collection_date:%Y%m%d}-"
            last = BloodCollection.objects.filter(
                customer=self.customer,
                collection_no__startswith=prefix
            ).order_by("-collection_no").first()

            number = (
                int(last.collection_no.split("-")[-1]) + 1
                if last else 1
            )
            self.collection_no = f"{prefix}{number:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.collection_no} - {self.bag_no}"


class BloodScreening(models.Model):

    TEST_CHOICES = [
        ("Pending", "Pending"),
        ("Non-Reactive", "Non-Reactive"),
        ("Reactive", "Reactive"),
        ("Inconclusive", "Inconclusive"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT
    )
    collection = models.OneToOneField(
        BloodCollection, on_delete=models.PROTECT,
        related_name="screening"
    )

    hiv = models.CharField(max_length=20, choices=TEST_CHOICES, default="Pending")
    hbsag = models.CharField(max_length=20, choices=TEST_CHOICES, default="Pending")
    hcv = models.CharField(max_length=20, choices=TEST_CHOICES, default="Pending")
    syphilis = models.CharField(max_length=20, choices=TEST_CHOICES, default="Pending")
    malaria = models.CharField(max_length=20, choices=TEST_CHOICES, default="Pending")

    confirmed_blood_group = models.CharField(
        max_length=10, choices=Donor.BLOOD_GROUP_CHOICES,
        default="Unknown"
    )
    blood_group_confirmed = models.BooleanField(default=False)

    approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="blood_screenings_approved"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    def clean(self):
        tests = [
            self.hiv, self.hbsag, self.hcv,
            self.syphilis, self.malaria
        ]

        if self.approved:
            if not all(test == "Non-Reactive" for test in tests):
                raise ValidationError(
                    "All screening tests must be Non-Reactive before approval."
                )
            if not self.blood_group_confirmed or self.confirmed_blood_group == "Unknown":
                raise ValidationError(
                    "Confirmed blood group is required before approval."
                )
            if not self.approved_by:
                raise ValidationError(
                    "Authorized staff approval is required."
                )

    def __str__(self):
        return f"Screening - {self.collection.bag_no}"


class BloodIssue(models.Model):

    CROSSMATCH_CHOICES = [
        ("Pending", "Pending"),
        ("Compatible", "Compatible"),
        ("Incompatible", "Incompatible"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT,
        related_name="bloodbank_issues"
    )
    collection = models.OneToOneField(
        BloodCollection, on_delete=models.PROTECT,
        related_name="blood_issue"
    )
    issue_date = models.DateField(default=timezone.localdate)
    patient_name = models.CharField(max_length=150)
    patient_id = models.CharField(max_length=50, blank=True)
    hospital_ward = models.CharField(max_length=150, blank=True)
    crossmatch_status = models.CharField(
        max_length=20, choices=CROSSMATCH_CHOICES,
        default="Pending"
    )
    crossmatch_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="blood_crossmatches"
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="blood_issues_done"
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if not self.collection_id:
            return

        if self.collection.status != "Available":
            raise ValidationError("This blood unit is not available.")

        if self.collection.expiry_date < self.issue_date:
            raise ValidationError("Expired blood unit cannot be issued.")

        screening = getattr(self.collection, "screening", None)

        if not screening or not screening.approved:
            raise ValidationError(
                "Approved blood screening is required."
            )

        if self.crossmatch_status != "Compatible":
            raise ValidationError(
                "Compatible crossmatch approval is required."
            )

        if not self.crossmatch_by or not self.issued_by:
            raise ValidationError(
                "Authorized staff details are required."
            )

    def __str__(self):
        return f"{self.patient_name} - {self.collection.bag_no}"


class BloodTransaction(models.Model):

    TYPE_CHOICES = [
        ("Collection", "Collection"),
        ("Screening Approval", "Screening Approval"),
        ("Blood Issue", "Blood Issue"),
        ("Discard", "Discard"),
        ("Adjustment", "Adjustment"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT,
        related_name="bloodbank_transactions"
    )
    collection = models.ForeignKey(
        BloodCollection, on_delete=models.PROTECT,
        related_name="transactions"
    )
    transaction_type = models.CharField(
        max_length=30, choices=TYPE_CHOICES
    )
    transaction_date = models.DateTimeField(default=timezone.now)
    details = models.TextField(blank=True)
    quantity_ml = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]

    def __str__(self):
        return f"{self.transaction_type} - {self.collection.bag_no}"
