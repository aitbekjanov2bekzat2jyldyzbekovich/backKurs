from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Assignment,
    Course,
    CourseInvite,
    CoursePlan,
    Enrollment,
    Grade,
    Lesson,
    Question,
    Schedule,
    Submission,
    User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Role', {'fields': ('role',)}),
    )

    list_filter = (*UserAdmin.list_filter, 'role', 'is_active')
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role', {'fields': ('role',)}),
    )


admin.site.register(Course)
admin.site.register(Enrollment)
admin.site.register(CourseInvite)
admin.site.register(Lesson)
admin.site.register(CoursePlan)
admin.site.register(Schedule)
admin.site.register(Assignment)
admin.site.register(Question)
admin.site.register(Submission)
admin.site.register(Grade)
