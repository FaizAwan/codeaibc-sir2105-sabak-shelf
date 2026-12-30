from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPERADMIN = "superadmin", "Super admin"
        SCHOOL_ADMIN = "school_admin", "School admin"
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"

    # Students are stored as "<school code>/<local_username>", so a name only has to be unique in its school.
    role = models.CharField(max_length=12, choices=Role.choices)
    school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT, related_name="users")
    class_level = models.ForeignKey("schools.ClassLevel", null=True, blank=True, on_delete=models.PROTECT)
    local_username = models.CharField(max_length=60, blank=True)
    must_change_password = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role="superadmin", school=None) | models.Q(~models.Q(role="superadmin"), school__isnull=False),
                name="only_superadmin_has_no_school",
            ),
            models.CheckConstraint(
                condition=~models.Q(role="student") | models.Q(class_level__isnull=False), name="student_has_class"
            ),
        ]

    @property
    def display_name(self):
        return self.first_name or self.local_username or self.username


class LoginFailure(models.Model):
    key = models.CharField(max_length=200, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class UsedToken(models.Model):
    """A form that has been saved. See accounts/once.py."""

    token = models.UUIDField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)
