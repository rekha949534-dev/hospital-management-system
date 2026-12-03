
from decimal import Decimal

from django.db.models import Sum

from hospital.models import Bill
from pathology.models import PathologyReceipt
from radiology.models import RadiologyBooking

from billing.models import (
    PharmacySale,
    IPDCharge,
    BloodBankCharge,
    AdditionalServiceCharge,
    BillingSourcePayment,
    BillingDiscount,
    BillingRefund,
)


ZERO = Decimal("0.00")


def get_bill_status(total, paid):
    total = Decimal(str(total or 0))
    paid = Decimal(str(paid or 0))

    due = total - paid

    if due <= ZERO:
        return "PAID"
    elif paid > ZERO:
        return "PARTIAL"

    return "DUE"


def get_department_bills(customer):

    bills = []

    # --------------------------------
    # 1. HOSPITAL BILLS
    # --------------------------------
    hospital_bills = Bill.objects.filter(
        customer=customer
    ).select_related("patient")

    for bill in hospital_bills:

        total = Decimal(str(bill.total_amount or ZERO))
        paid = Decimal(str(bill.paid_amount or ZERO))

        bills.append({
            "department": "Hospital",
            "source_module": "hospital",
            "source_id": bill.pk,
            "bill_number": bill.bill_number,
            "bill_date": bill.bill_date,
            "patient_name": bill.patient.patient_name,
            "patient_code": bill.patient.patient_code,
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 2. PATHOLOGY RECEIPTS
    # --------------------------------
    pathology_receipts = PathologyReceipt.objects.filter(
        customer=customer
    ).select_related("patient")

    for receipt in pathology_receipts:

        total = (
            Decimal(str(receipt.total_amount or ZERO))
            - Decimal(str(receipt.discount or ZERO))
        )

        paid = Decimal(str(receipt.paid_amount or ZERO))
        patient = receipt.patient

        bills.append({
            "department": "Pathology",
            "source_module": "pathology",
            "source_id": receipt.pk,
            "bill_number": receipt.receipt_no,
            "bill_date": receipt.receipt_date,
            "patient_name": patient.patient_name,
            "patient_code": "",
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 3. RADIOLOGY BOOKINGS
    # --------------------------------
    radiology_bookings = RadiologyBooking.objects.filter(
        customer=customer
    ).exclude(
        status__iexact="cancelled"
    ).select_related("patient")

    for booking in radiology_bookings:

        total = Decimal(str(booking.net_amount or ZERO))
        paid = Decimal(str(booking.total_paid or ZERO))

        bills.append({
            "department": "Radiology",
            "source_module": "radiology",
            "source_id": booking.pk,
            "bill_number": (
                booking.receipt_number or f"RAD-{booking.pk}"
            ),
            "bill_date": booking.booking_date,
            "patient_name": booking.patient.patient_name,
            "patient_code": booking.patient.patient_code,
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 4. PHARMACY SALES
    # --------------------------------
    pharmacy_sales = PharmacySale.objects.filter(
        customer=customer
    ).select_related(
        "patient"
    ).prefetch_related(
        "payments"
    )

    for sale in pharmacy_sales:

        total = Decimal(str(sale.total_amount or ZERO))

        payment_total = sale.payments.aggregate(
            total=Sum("amount")
        )["total"]

        paid = Decimal(str(payment_total or ZERO))

        bills.append({
            "department": "Pharmacy",
            "source_module": "pharmacy",
            "source_id": sale.pk,
            "bill_number": sale.invoice_number,
            "bill_date": sale.sale_date,
            "patient_name": sale.patient.patient_name,
            "patient_code": sale.patient.patient_code,
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 5. IPD CHARGES
    # --------------------------------
    ipd_charges = IPDCharge.objects.filter(
        customer=customer,
        is_billed=False,
        hospital_bill__isnull=True,
    ).select_related("admission__patient")

    for charge in ipd_charges:

        current_paid = BillingSourcePayment.objects.filter(
            customer=customer,
            source_module="ipd",
            source_id=charge.pk,
        ).aggregate(
            total=Sum("amount")
        )["total"] or ZERO

        total = Decimal(str(charge.amount or ZERO))
        paid = Decimal(str(current_paid))

        patient = charge.admission.patient

        bills.append({
            "department": "IPD",
            "source_module": "ipd",
            "source_id": charge.pk,
            "bill_number": f"IPD-{charge.pk}",
            "bill_date": charge.charge_date,
            "patient_name": (
                getattr(patient, "name", "")
                or getattr(patient, "patient_name", "")
            ),
            "patient_code": getattr(patient, "patient_code", ""),
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 6. BLOOD BANK CHARGES
    # --------------------------------
    blood_charges = BloodBankCharge.objects.filter(
        customer=customer,
        is_billed=False,
        hospital_bill__isnull=True,
    ).select_related(
        "patient",
        "blood_issue",
    )

    for charge in blood_charges:

        current_paid = BillingSourcePayment.objects.filter(
            customer=customer,
            source_module="bloodbank",
            source_id=charge.pk,
        ).aggregate(
            total=Sum("amount")
        )["total"] or ZERO

        total = Decimal(str(charge.amount or ZERO))
        paid = Decimal(str(current_paid))

        patient = charge.patient

        patient_name = (
            getattr(patient, "name", "")
            or getattr(patient, "patient_name", "")
            if patient else ""
        )

        patient_code = (
            getattr(patient, "patient_code", "")
            if patient else ""
        )

        if not patient_name and charge.blood_issue:
            patient_name = charge.blood_issue.patient_name

        if not patient_code and charge.blood_issue:
            patient_code = charge.blood_issue.patient_id

        bills.append({
            "department": "Blood Bank",
            "source_module": "bloodbank",
            "source_id": charge.pk,
            "bill_number": f"BB-{charge.pk}",
            "bill_date": charge.charge_date,
            "patient_name": patient_name,
            "patient_code": patient_code,
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 7. EMERGENCY AND OTHER SERVICES
    # --------------------------------
    additional_charges = AdditionalServiceCharge.objects.filter(
        customer=customer
    ).select_related("patient")

    for charge in additional_charges:

        source_module = (
            "emergency"
            if charge.service_type == "EMERGENCY"
            else "other"
        )

        department = (
            "Emergency"
            if source_module == "emergency"
            else "Other Services"
        )

        current_paid = BillingSourcePayment.objects.filter(
            customer=customer,
            source_module=source_module,
            source_id=charge.pk,
        ).aggregate(
            total=Sum("amount")
        )["total"] or ZERO

        total = Decimal(str(charge.amount or ZERO))
        paid = Decimal(str(current_paid))

        patient = charge.patient

        patient_name = (
            getattr(patient, "name", "")
            or getattr(patient, "patient_name", "")
            if patient else ""
        )

        patient_code = (
            getattr(patient, "patient_code", "")
            if patient else ""
        )

        bills.append({
            "department": department,
            "source_module": source_module,
            "source_id": charge.pk,
            "bill_number": (
                charge.bill_number or f"SVC-{charge.pk}"
            ),
            "bill_date": charge.service_date,
            "patient_name": patient_name or "Walk-in Patient",
            "patient_code": patient_code,
            "total_amount": total,
            "paid_amount": paid,
            "due_amount": total - paid,
            "status": get_bill_status(total, paid),
        })

    # --------------------------------
    # 8. COMPLETED REFUND ADJUSTMENTS
    # --------------------------------
    completed_refunds = BillingRefund.objects.filter(
        customer=customer,
        status="COMPLETED",
    ).values(
        "source_module",
        "source_bill_id",
    ).annotate(
        refund_total=Sum("amount")
    )

    refund_map = {
        (
            item["source_module"],
            item["source_bill_id"],
        ): Decimal(str(item["refund_total"] or ZERO))
        for item in completed_refunds
    }

    # --------------------------------
    # 9. APPROVED DISCOUNT ADJUSTMENTS
    # --------------------------------
    approved_discounts = BillingDiscount.objects.filter(
        customer=customer,
        status="APPROVED",
    ).values(
        "source_module",
        "source_bill_id",
    ).annotate(
        discount_total=Sum("discount_amount")
    )

    discount_map = {
        (
            item["source_module"],
            item["source_bill_id"],
        ): Decimal(str(item["discount_total"] or ZERO))
        for item in approved_discounts
    }

    # --------------------------------
    # 10. APPLY REFUNDS AND DISCOUNTS
    # --------------------------------
    for bill_item in bills:

        source_key = (
            bill_item["source_module"],
            bill_item["source_id"],
        )

        original_total = Decimal(
            str(bill_item["total_amount"] or ZERO)
        )

        original_paid = Decimal(
            str(bill_item["paid_amount"] or ZERO)
        )

        # Completed refunds reduce net received payments.
        refund_amount = refund_map.get(
            source_key,
            ZERO,
        )

        refund_amount = min(
            refund_amount,
            original_paid,
        )

        net_paid = max(
            ZERO,
            original_paid - refund_amount,
        )

        # Approved discounts reduce the central bill total.
        discount_amount = discount_map.get(
            source_key,
            ZERO,
        )

        discount_amount = min(
            discount_amount,
            original_total,
        )

        adjusted_total = max(
            ZERO,
            original_total - discount_amount,
        )

        due_amount = adjusted_total - net_paid

        bill_item["original_total_amount"] = original_total
        bill_item["original_paid_amount"] = original_paid

        bill_item["discount_amount"] = discount_amount
        bill_item["refund_amount"] = refund_amount

        bill_item["total_amount"] = adjusted_total
        bill_item["paid_amount"] = net_paid
        bill_item["due_amount"] = due_amount

        bill_item["status"] = get_bill_status(
            adjusted_total,
            net_paid,
        )

    # --------------------------------
    # 11. SORT: LATEST BILLS FIRST
    # --------------------------------
    def _bill_sort_key(item):
        bill_date = item.get("bill_date")

        if hasattr(bill_date, "date"):
            bill_date = bill_date.date()

        if bill_date is None:
            bill_date = ""

        return (
            str(bill_date),
            item.get("source_id", 0),
        )

    bills.sort(
        key=_bill_sort_key,
        reverse=True,
    )

    return bills
