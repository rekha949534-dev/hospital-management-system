
from django.core.management.base import BaseCommand
from accounts.models import Customer, Product


class Command(BaseCommand):
    help = "Create products and assign existing customers"

    def handle(self, *args, **options):

        hospital, _ = Product.objects.update_or_create(
            code="hospital",
            defaults={
                "name": "Hospital Management System",
                "is_active": True,
            }
        )

        pathology, _ = Product.objects.update_or_create(
            code="pathology",
            defaults={
                "name": "Pathology Software",
                "is_active": True,
            }
        )

        assigned = 0

        for customer in Customer.objects.all():
            if customer.product == "hospital":
                customer.products.add(hospital)
                assigned += 1

            elif customer.product == "pathology":
                customer.products.add(pathology)
                assigned += 1

        self.stdout.write(
            self.style.SUCCESS("Products created successfully.")
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Existing customers assigned: {assigned}"
            )
        )
