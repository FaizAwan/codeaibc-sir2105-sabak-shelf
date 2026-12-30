from django.db import models


class LessonProgress(models.Model):
    student = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="progress")
    lesson = models.ForeignKey("library.Lesson", on_delete=models.CASCADE, related_name="progress")
    opened_at = models.DateTimeField(auto_now_add=True)
    video_done = models.BooleanField(default=False)
    pdf_opened = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "lesson"], name="one_progress_per_lesson")]


class QuizAttempt(models.Model):
    student = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="attempts")
    lesson = models.ForeignKey("library.Lesson", on_delete=models.CASCADE, related_name="attempts")
    # The result stays when the quiz is later changed or deleted.
    quiz = models.ForeignKey("library.Quiz", null=True, on_delete=models.SET_NULL, related_name="attempts")
    answers = models.JSONField(help_text="List of {question, answer, ok} as they were when answered.")
    score = models.PositiveSmallIntegerField()
    total = models.PositiveSmallIntegerField()
    token = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["student", "token"], name="one_attempt_per_token")]

    @property
    def percent(self):
        return round(self.score * 100 / self.total) if self.total else 0

    @property
    def passed(self):
        return self.score * 2 >= self.total
