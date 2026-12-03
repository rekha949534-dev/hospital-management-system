
from django.urls import path
from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("categories/", views.category_list, name="categories"),
    path("suppliers/", views.supplier_list, name="suppliers"),
    path("departments/", views.department_list, name="departments"),
    path("items/", views.item_list, name="items"),
    path("purchase/", views.purchase_create, name="purchase"),
    path("issue/", views.issue_create, name="issue"),
    path("stock/", views.stock_list, name="stock"),
    path("low-stock/", views.low_stock_report, name="low_stock"),
    path("adjustment/", views.adjustment_create, name="adjustment"),
    path("purchase-return/", views.return_create, name="purchase_return"),
    path("transactions/", views.transactions, name="transactions"),
    path("expiry/", views.expiry_report, name="expiry"),
]
