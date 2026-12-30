from django.core.validators import RegexValidator
from django.db import models

from library.storage import private_storage, upload_path


class ClassLevel(models.Model):
    number = models.PositiveSmallIntegerField(unique=True)

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return f"Class {self.number}"


class Subject(models.Model):
    ICONS = [(i, i.title()) for i in ("book", "calc", "flask", "globe", "laptop", "moon", "landmark", "map")]
    name = models.CharField(max_length=60, unique=True)
    icon = models.CharField(max_length=20, choices=ICONS, default="book")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class School(models.Model):
    class Status(models.TextChoices):
        TRIAL = "trial", "Trial"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    name = models.CharField(max_length=150)
    code = models.CharField(
        max_length=12, unique=True,
        validators=[RegexValidator(r"^[a-z0-9]{4,12}$", "Use 4 to 12 small letters or numbers.")],
    )
    city = models.CharField(max_length=80, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    logo = models.FileField(storage=private_storage, upload_to=upload_path, blank=True)
    plan = models.ForeignKey("billing.Plan", on_delete=models.PROTECT, related_name="schools")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.TRIAL)
    paid_until = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def is_closed(self):
        """Suspended or archived by the super admin: nobody in the school may log in."""
        return self.status == self.Status.SUSPENDED or self.archived_at is not None


class TeachingAssignment(models.Model):
    teacher = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="teaching")
    class_level = models.ForeignKey(ClassLevel, on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["teacher", "class_level", "subject"], name="unique_teaching")]

    def __str__(self):
        return f"{self.class_level} {self.subject}"


class DemoRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        APPROVED = "approved", "School created"
        CLOSED = "closed", "Closed"

    CLASSES = [(c, c) for c in ("Class 3 to 5", "Class 6 to 7", "Class 3 to 7", "Just one pilot class")]
    school_name = models.CharField(max_length=150)
    whatsapp = models.CharField(max_length=20)
    classes = models.CharField(max_length=40, choices=CLASSES)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    school = models.OneToOneField(School, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


# The shelf now runs Class 2 to 12, so demo requests ask in those ranges.
DemoRequest.CLASSES = [
    ("Class 2 to 5", "Class 2 to 5"),
    ("Class 6 to 8", "Class 6 to 8"),
    ("Class 9 to 10", "Class 9 to 10"),
    ("Class 11 to 12", "Class 11 to 12"),
    ("Class 2 to 12", "Class 2 to 12 (all)"),
]
DemoRequest._meta.get_field("classes").choices = DemoRequest.CLASSES



class PasswordResetRequest(models.Model):
    """Forgot-password request handled by the super admin (no email server)."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        DONE = "done", "Password reset"
        CLOSED = "closed", "Closed"

    username_or_email = models.CharField(max_length=150)
    school_name = models.CharField(max_length=150, blank=True)
    contact = models.CharField(max_length=150, help_text="WhatsApp number or email to reply on")
    note = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Password reset for {self.username_or_email}"
