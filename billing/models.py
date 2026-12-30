from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from library.storage import private_storage, upload_path


class Plan(models.Model):
    """Blank limits mean unlimited."""

    name = models.CharField(max_length=60, unique=True)
    monthly_price = models.PositiveIntegerField(default=0)
    max_students = models.PositiveIntegerField(null=True, blank=True)
    max_classes = models.PositiveIntegerField(null=True, blank=True)
    max_subjects = models.PositiveIntegerField(null=True, blank=True)
    is_custom = models.BooleanField(default=False, help_text="Show 'Custom' instead of a price.")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.name


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Not accepted"

    class Method(models.TextChoices):
        BANK = "bank", "Bank transfer"
        EASYPAISA = "easypaisa", "EasyPaisa"
        JAZZCASH = "jazzcash", "JazzCash"

    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="payments")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    months = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(12)])
    amount = models.PositiveIntegerField()
    method = models.CharField(max_length=10, choices=Method.choices)
    receipt = models.FileField(storage=private_storage, upload_to=upload_path)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reason = models.CharField(max_length=200, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def expected(self):
        return None if self.plan.is_custom else self.plan.monthly_price * self.months


class PaymentInfo(models.Model):
    """One row: how schools should pay. Edited by the super admin."""

    text = models.TextField(blank=True, max_length=2000)

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]
