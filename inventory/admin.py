from django.contrib import admin
from .models import *

admin.site.register([ItemCategory, Supplier, Department, Item, Purchase, PurchaseLine,
                     StockTransaction, DepartmentIssue, DepartmentIssueLine, PurchaseReturn])
