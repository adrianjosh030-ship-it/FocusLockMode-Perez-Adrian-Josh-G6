from django.conf import settings
from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
)
from django.db import models
from django.db.models import Q

MIN_MINUTES = 5
MAX_MINUTES = 240


class Category(models.Model):
    """A label a student makes for their sessions, e.g. "Math"."""

    # CASCADE: if the student is deleted, their categories go too.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="focus_categories")
    name = models.CharField(max_length=50)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [
            # A student cannot have two categories with the same name.
            models.UniqueConstraint(fields=["user", "name"], name="unique_category_per_user"),
        ]

    def __str__(self):
        return self.name


class FocusSession(models.Model):
    PLANNED = "planned"
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"
    STATUS_CHOICES = [
        (PLANNED, "Planned"),
        (ACTIVE, "Active"),
        (COMPLETED, "Completed"),
        (ABANDONED, "Abandoned"),
    ]

    # CASCADE: a session belongs to its student, so it is deleted with the student.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="focus_sessions")
    # SET_NULL: deleting a category must NOT delete the sessions that used it.
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions")
    title = models.CharField(max_length=120, validators=[MinLengthValidator(3)])
    planned_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(MIN_MINUTES), MaxValueValidator(MAX_MINUTES)],
        help_text="Between 5 and 240 minutes.",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PLANNED)
    notes = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # The database itself allows only one active session per student.
            models.UniqueConstraint(
                fields=["user"], condition=Q(status="active"), name="one_active_session_per_user"
            ),
            # The database itself rejects minutes outside 5-240.
            models.CheckConstraint(
                condition=Q(planned_minutes__gte=MIN_MINUTES, planned_minutes__lte=MAX_MINUTES),
                name="planned_minutes_between_5_and_240",
            ),
        ]

    @property
    def is_finished(self):
        return self.status in (self.COMPLETED, self.ABANDONED)

    def __str__(self):
        return f"{self.title} ({self.status})"
