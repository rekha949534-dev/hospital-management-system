INVENTORY MANAGEMENT MODULE - INSTALLATION

IMPORTANT:
Yeh ZIP ek Django app module hai, poora Hospital Management project nahi.
Is module mein existing project ke accounts.models.Customer model aur
request.user.customer relation ka assumption hai. Apne project ke backup ke baad install karein.

1) ZIP extract karein.
2) inventory folder ko manage.py ke same level par copy karein.
3) settings.py ke INSTALLED_APPS mein add karein:
       "inventory",
4) project ke root urls.py mein include add karein:
       path("hospital/inventory/", include("inventory.urls")),
   Ensure: from django.urls import path, include
5) Agar root urls mein hospital namespace /hospital/ include structure alag hai,
   to path ko apne existing URL pattern ke hisaab se adjust karein.
6) Run:
       python manage.py makemigrations inventory
       python manage.py migrate
       python manage.py check
7) Browser:
       http://127.0.0.1:8000/hospital/inventory/

MODULE FEATURES:
- Item Categories
- Item Master
- Supplier Management
- Department Management
- Purchase Entry (multiple line items, stock inward)
- Current Stock and Low Stock indicator
- Department-wise Issue (stock validation)
- Purchase Return (stock reduction)
- Stock Adjustment In/Out
- Stock Transaction History
- Expiry Report

IMPORTANT LIMITATIONS / NEXT DEVELOPMENT:
- This is a starter implementation, not a certified hospital inventory or pharmacy system.
- Batch-level stock valuation, FIFO/FEFO allocation, tax/GST invoice calculations,
  purchase approval, return-to-vendor document workflow, near-expiry alerts,
  medicine schedule controls, barcode labels, and role-specific permissions need
  further implementation before production use.
- Expiry report lists transaction records with expiry dates; it is not a fully
  reconciled batch ledger. Verify stock physically and test all workflows first.
- Do not use this module for medication dispensing decisions without appropriate
  clinical/pharmacy review.
- The code is tenant-scoped by customer in its list/query views; test tenant isolation
  before production deployment.
