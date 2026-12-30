from django.urls import path

from . import views

urlpatterns = [
    path("school/billing/", views.school_billing, name="school_billing"),
    path("manage/payments/", views.payments, name="manage_payments"),
    path("manage/payments/<int:pk>/", views.payment, name="manage_payment"),
    path("manage/plans/", views.plans, name="manage_plans"),
    path("manage/plans/new/", views.plan, name="manage_plan_new"),
    path("manage/plans/<int:pk>/", views.plan, name="manage_plan"),
    path("files/receipt/<int:pk>/", views.receipt, name="receipt"),
]
