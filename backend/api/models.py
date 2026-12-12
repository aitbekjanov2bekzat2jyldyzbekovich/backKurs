from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        TEACHER = 'teacher', 'Teacher'
        STUDENT = 'student', 'Student'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_staff = True
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username


class Notification(models.Model):
    class Event(models.TextChoices):
        LOGIN = 'login', 'Login'
        COURSE_ENROLLED = 'course_enrolled', 'Course enrollment'
        LESSON_UPDATED = 'lesson_updated', 'Lesson updated'
        SUBMISSION_SUBMITTED = 'submission_submitted', 'Submission received'
        SUBMISSION_GRADED = 'submission_graded', 'Submission graded'

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    event = models.CharField(max_length=32, choices=Event.choices)
    title = models.CharField(max_length=200)
    message = models.CharField(max_length=500)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')

    def __str__(self):
        return f'{self.title} - {self.recipient}'


class Course(models.Model):
    class Format(models.TextChoices):
        ONLINE = 'online', 'Онлайн'
        OFFLINE = 'offline', 'Офлайн'

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    cover = models.ImageField(upload_to='course_covers/', blank=True, null=True)
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    format = models.CharField(
        max_length=20,
        choices=Format.choices,
        default=Format.ONLINE,
    )
    address = models.CharField(max_length=255, blank=True)
    is_blocked = models.BooleanField(default=False)
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='courses',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        COMPLETED = 'completed', 'Completed'
        CANCELED = 'canceled', 'Canceled'

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='enrollments')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('course', 'student'),
                name='unique_course_student',
            )
        ]
        ordering = ('-joined_at',)

    def __str__(self):
        return f'{self.student} - {self.course}'


class CourseInvite(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='invites')
    code = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_invites',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    max_uses = models.PositiveIntegerField(blank=True, null=True)
    uses = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f'{self.course}: {self.code}'


class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True)
    pdf = models.FileField(upload_to='lesson_pdfs/', blank=True, null=True)
    order = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('course', 'order', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('course', 'order'),
                name='unique_lesson_order_per_course',
            )
        ]

    def __str__(self):
        return self.title


class LessonProgress(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='progress')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lesson_progress')
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('lesson', 'student'),
                name='unique_lesson_progress',
            )
        ]
        ordering = ('completed_at',)


class CoursePlan(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='plans')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ('course', 'order', 'id')

    def __str__(self):
        return f'{self.course}: {self.title}'


class Schedule(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='schedule')
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.SET_NULL,
        related_name='schedules',
        blank=True,
        null=True,
    )
    title = models.CharField(max_length=200)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=200, blank=True)
    online_link = models.URLField(blank=True)

    class Meta:
        ordering = ('date', 'start_time')

    def __str__(self):
        return f'{self.title} ({self.date})'


class Assignment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='assignments')
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.SET_NULL,
        related_name='assignments',
        blank=True,
        null=True,
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_test = models.BooleanField(default=False)
    due_date = models.DateTimeField(blank=True, null=True)
    max_score = models.PositiveIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('due_date', '-created_at')

    def __str__(self):
        return self.title


class Question(models.Model):
    class QuestionType(models.TextChoices):
        TEXT = 'text', 'Text'
        SINGLE = 'single', 'Single choice'
        MULTIPLE = 'multiple', 'Multiple choice'

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.TEXT,
    )
    choices = models.JSONField(default=list, blank=True)
    correct_answer = models.JSONField(default=None, blank=True, null=True)
    points = models.PositiveIntegerField(default=1)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ('assignment', 'order', 'id')

    def __str__(self):
        return self.text[:80]


class Submission(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        SUBMITTED = 'submitted', 'Submitted'
        GRADED = 'graded', 'Graded'

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submissions')
    answers = models.JSONField(default=dict, blank=True)
    answer = models.TextField(blank=True)
    file = models.FileField(upload_to='submission_files/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    submitted_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('assignment', 'student'),
                name='unique_assignment_student_submission',
            )
        ]
        ordering = ('-submitted_at',)

    def __str__(self):
        return f'{self.student} - {self.assignment}'


class Grade(models.Model):
    submission = models.OneToOneField(
        Submission,
        on_delete=models.CASCADE,
        related_name='grade',
    )
    score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    feedback = models.TextField(blank=True)
    graded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='graded_submissions',
        blank=True,
        null=True,
    )
    graded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-graded_at',)

    def __str__(self):
        return f'{self.submission}: {self.score}'
