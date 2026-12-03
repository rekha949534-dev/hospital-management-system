
from django.urls import path
from . import views

urlpatterns = [
    path("", views.user_login, name="login"),

    path("logout/", views.user_logout, name="logout"),

    # Customer Management
    path(
        "owner/create-customer/",
        views.create_customer,
        name="create_customer"
    ),

    path(
        "owner/customers/",
        views.customer_list,
        name="customer_list"
    ),

    path(
        "owner/customer/edit/<int:customer_id>/",
        views.edit_customer,
        name="edit_customer"
    ),

    # License Management
    path(
        "owner/manage-license/<int:customer_id>/",
        views.manage_license,
        name="manage_license"
    ),
    path(
       "owner/customer/delete/<int:customer_id>/",
       views.delete_customer,
        name="delete_customer"
    ),
    path(
        "owner/customer/view/<int:customer_id>/",
        views.view_customer,
        name="view_customer"
    ),
]
