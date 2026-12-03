
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings


class Customer(models.Model):

    PRODUCT_CHOICES = [
        ("hospital", "Hospital Management System"),
        ("pathology", "Pathology Software"),
    ]

    LICENSE_CHOICES = [
        ("demo", "Demo"),
        ("free", "Free"),
        ("paid", "Paid"),
        ("lifetime", "Lifetime"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("suspended", "Suspended"),
        ("inactive", "Inactive"),
    ]

    customer_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)

    # Old address field - keep existing customer data safe
    address = models.TextField(blank=True)

    # New Hospital Address Information
    hospital_location = models.CharField(max_length=200, blank=True)
    block = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    pin_code = models.CharField(max_length=10, blank=True)
    landmark = models.CharField(max_length=200, blank=True)

    # Product Selection
    product = models.CharField(
        max_length=20,
        choices=PRODUCT_CHOICES,
        default="hospital"
    )

    # License Information
    license_type = models.CharField(
        max_length=20,
        choices=LICENSE_CHOICES,
        default="demo"
    )

    license_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active"
    )

    license_start_date = models.DateField(null=True, blank=True)
    license_expiry_date = models.DateField(null=True, blank=True)

    validity_days = models.PositiveIntegerField(default=15)

    license_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_customers"
    )
    products = models.ManyToManyField(
         "Product",
          blank=True,
          related_name="customers"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.customer_name


class User(AbstractUser):

    ROLE_CHOICES = [
        ("owner", "Software Owner"),
        ("customer", "Customer / Hospital Owner"),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="customer"
    )

    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users"
    )

    def __str__(self):
        return self.username

    @property
    def is_software_owner(self):
        return self.is_superuser or self.role == "owner"
class Product(models.Model):
    code = models.CharField(
        max_length=20,
        choices=Customer.PRODUCT_CHOICES,
        unique=True
    )

    name = models.CharField(max_length=100)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name