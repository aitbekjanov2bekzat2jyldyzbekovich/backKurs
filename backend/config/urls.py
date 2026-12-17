"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from rest_framework_simplejwt.views import TokenRefreshView

from api.views import (
    AdminCourseDetailView,
    AdminCoursesView,
    AdminGradeDetailView,
    AdminGradesView,
    AdminStatsView,
    AdminUserDetailView,
    AdminUsersView,
    InviteInfoView,
    InviteJoinView,
    CourseLessonsView,
    CoursePlanView,
    CourseScheduleView,
    StudentCourseAssignmentsView,
    StudentAssignmentSubmitView,
    StudentCourseProgressView,
    LoginView,
    LessonProgressView,
    LogoutView,
    RegisterView,
    StudentCoursesView,
    TeacherCourseDetailView,
    TeacherCoursesView,
    TeacherCourseStudentsView,
    TeacherCourseInviteDetailView,
    TeacherCourseInvitesView,
    TeacherCourseLessonsView,
    TeacherCoursePlansView,
    TeacherCoursePlanDetailView,
    TeacherCourseScheduleView,
    TeacherCourseScheduleDetailView,
    TeacherCourseSubmissionsView,
    TeacherSubmissionGradeView,
    TeacherCourseAssignmentsView,
    TeacherAssignmentDetailView,
    TeacherAssignmentQuestionsView,
    TeacherQuestionDetailView,
    TeacherLessonDetailView,
    UserMeView,
    UserNotificationsClearView,
    UserNotificationReadView,
    UserNotificationsReadAllView,
    UserNotificationsView,
    health_check,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('web.urls')),
    path('api/health/', health_check, name='health-check'),
    path('api/auth/register/', RegisterView.as_view(), name='auth-register'),
    path('api/auth/login/', LoginView.as_view(), name='auth-login'),
    path('api/auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='auth-refresh'),
    path('api/auth/me/', UserMeView.as_view(), name='auth-me'),
    path('api/notifications/', UserNotificationsView.as_view(), name='user-notifications'),
    path('api/notifications/read-all/', UserNotificationsReadAllView.as_view(), name='user-notifications-read-all'),
    path('api/notifications/clear/', UserNotificationsClearView.as_view(), name='user-notifications-clear'),
    path('api/notifications/<int:notification_id>/read/', UserNotificationReadView.as_view(), name='user-notification-read'),
    path('api/teacher/courses/', TeacherCoursesView.as_view(), name='teacher-courses'),
    path('api/teacher/courses/<int:course_id>/', TeacherCourseDetailView.as_view(), name='teacher-course-detail'),
    path('api/teacher/courses/<int:course_id>/students/', TeacherCourseStudentsView.as_view(), name='teacher-course-students'),
    path('api/teacher/courses/<int:course_id>/invites/', TeacherCourseInvitesView.as_view(), name='teacher-course-invites'),
    path('api/teacher/courses/<int:course_id>/invites/<str:code>/', TeacherCourseInviteDetailView.as_view(), name='teacher-course-invite-detail'),
    path('api/teacher/courses/<int:course_id>/lessons/', TeacherCourseLessonsView.as_view(), name='teacher-course-lessons'),
    path('api/teacher/lessons/<int:lesson_id>/', TeacherLessonDetailView.as_view(), name='teacher-lesson-detail'),
    path('api/teacher/courses/<int:course_id>/plans/', TeacherCoursePlansView.as_view(), name='teacher-course-plans'),
    path('api/teacher/courses/<int:course_id>/plans/<int:plan_id>/', TeacherCoursePlanDetailView.as_view(), name='teacher-course-plan-detail'),
    path('api/teacher/courses/<int:course_id>/schedule/', TeacherCourseScheduleView.as_view(), name='teacher-course-schedule'),
    path('api/teacher/courses/<int:course_id>/schedule/<int:schedule_id>/', TeacherCourseScheduleDetailView.as_view(), name='teacher-course-schedule-detail'),
    path('api/teacher/courses/<int:course_id>/assignments/', TeacherCourseAssignmentsView.as_view(), name='teacher-course-assignments'),
    path('api/teacher/courses/<int:course_id>/assignments/<int:assignment_id>/', TeacherAssignmentDetailView.as_view(), name='teacher-assignment-detail'),
    path('api/teacher/courses/<int:course_id>/assignments/<int:assignment_id>/questions/', TeacherAssignmentQuestionsView.as_view(), name='teacher-assignment-questions'),
    path('api/teacher/courses/<int:course_id>/assignments/<int:assignment_id>/questions/<int:question_id>/', TeacherQuestionDetailView.as_view(), name='teacher-question-detail'),
    path('api/teacher/courses/<int:course_id>/submissions/', TeacherCourseSubmissionsView.as_view(), name='teacher-course-submissions'),
    path('api/teacher/submissions/<int:submission_id>/grade/', TeacherSubmissionGradeView.as_view(), name='teacher-submission-grade'),
    path('api/invites/<str:code>/', InviteInfoView.as_view(), name='invite-info'),
    path('api/invites/<str:code>/join/', InviteJoinView.as_view(), name='invite-join'),
    path('api/student/courses/', StudentCoursesView.as_view(), name='student-courses'),
    path('api/courses/<int:course_id>/lessons/', CourseLessonsView.as_view(), name='course-lessons'),
    path('api/courses/<int:course_id>/plans/', CoursePlanView.as_view(), name='course-plans'),
    path('api/courses/<int:course_id>/schedule/', CourseScheduleView.as_view(), name='course-schedule'),
    path('api/courses/<int:course_id>/assignments/', StudentCourseAssignmentsView.as_view(), name='student-course-assignments'),
    path('api/courses/<int:course_id>/assignments/<int:assignment_id>/submit/', StudentAssignmentSubmitView.as_view(), name='student-assignment-submit'),
    path('api/courses/<int:course_id>/progress/', StudentCourseProgressView.as_view(), name='student-course-progress'),
    path('api/lessons/<int:lesson_id>/complete/', LessonProgressView.as_view(), name='lesson-complete'),
    path('api/admin/stats/', AdminStatsView.as_view(), name='admin-stats'),
    path('api/admin/users/', AdminUsersView.as_view(), name='admin-users'),
    path('api/admin/users/<int:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('api/admin/courses/', AdminCoursesView.as_view(), name='admin-courses'),
    path('api/admin/courses/<int:course_id>/', AdminCourseDetailView.as_view(), name='admin-course-detail'),
    path('api/admin/grades/', AdminGradesView.as_view(), name='admin-grades'),
    path('api/admin/grades/<int:grade_id>/', AdminGradeDetailView.as_view(), name='admin-grade-detail'),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
