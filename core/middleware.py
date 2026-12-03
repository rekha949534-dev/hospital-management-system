
from django.utils import timezone
from django.shortcuts import redirect


class CustomerLicenseMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if request.user.is_authenticated:

            # Software Owner ko block nahi karna
            if not request.user.is_software_owner:

                # Login, Logout aur License message page allowed
                allowed_paths = [
                    "/",
                    "/logout/",
                    "/account-inactive/",
                ]

                if request.path not in allowed_paths:

                    customer = request.user.customer

                    if not customer:
                        return redirect("account_inactive")

                    # Suspended ya Inactive license
                    if customer.license_status != "active":
                        return redirect("account_inactive")

                    # Expired license
                    if (
                        customer.license_expiry_date
                        and customer.license_expiry_date < timezone.localdate()
                    ):
                        return redirect("account_inactive")

        return self.get_response(request)
