from django.db import models
from django.db.models import Q

from .storage import private_storage, upload_path


class Book(models.Model):
    title = models.CharField(max_length=150)
    series = models.CharField(max_length=120, blank=True)
    edition = models.CharField(max_length=60, blank=True)
    publisher = models.CharField(max_length=120, blank=True)
    cover = models.FileField(storage=private_storage, upload_to=upload_path, blank=True)
    class_level = models.ForeignKey("schools.ClassLevel", on_delete=models.PROTECT, verbose_name="class")
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT)
    owner_school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT, related_name="own_books")
    schools = models.ManyToManyField("schools.School", through="SchoolBook", related_name="books")
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["class_level__number", "subject_id", "title"]

    def __str__(self):
        return f"{self.title} ({self.edition})" if self.edition else self.title


class SchoolBook(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "book"], name="unique_school_book")]


class Lesson(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="lessons")
    number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["number", "id"]

    def __str__(self):
        return f"{self.number}. {self.title}"


class LessonVideo(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="videos")
    title = models.CharField(max_length=200)
    youtube_id = models.CharField(max_length=11)
    minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    owner_school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        ordering = ["order", "id"]


class LessonPdf(models.Model):
    class Kind(models.TextChoices):
        NOTES = "notes", "Notes"
        WORKSHEET = "worksheet", "Worksheet"
        LICENSED = "licensed", "Licensed book"

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="pdfs")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.NOTES)
    file = models.FileField(storage=private_storage, upload_to=upload_path)
    size = models.PositiveBigIntegerField(default=0, editable=False)
    can_download = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)
    owner_school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(kind="licensed") | Q(owner_school__isnull=False), name="licensed_pdf_has_owner_school"
            )
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and self.file:
            self.size = self.file.size
        super().save(*args, **kwargs)


class Quiz(models.Model):
    """One quiz per lesson and owner: a shared one, plus one for each school that writes its own."""

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="quizzes")
    owner_school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["lesson", "owner_school"], nulls_distinct=False, name="one_quiz_per_owner")
        ]


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=500)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=300)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class LessonApproval(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="approvals")
    approved_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL)
    approved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "lesson"], name="one_approval_per_school")]


class StoredFile(models.Model):
    """An uploaded file kept in the database (CodeAIBC hosting). See library/dbstorage.py."""

    name = models.CharField(max_length=255, unique=True)
    size = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class StoredChunk(models.Model):
    file = models.ForeignKey(StoredFile, on_delete=models.CASCADE, related_name="chunks")
    n = models.PositiveIntegerField()
    data = models.BinaryField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["file", "n"], name="one_chunk_per_place")]
