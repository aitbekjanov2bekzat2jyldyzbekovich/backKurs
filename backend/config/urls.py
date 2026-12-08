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
from django.urls import path

from rest_framework_simplejwt.views import TokenRefreshView

from api.views import (
    AdminCourseDetailView,
    AdminCoursesView,
    AdminGradeDetailView,
    AdminGradesView,
    AdminStatsView,
    AdminUserDetailView,
    AdminUsersView,
    LoginView,
    LogoutView,
    RegisterView,
    UserMeView,
    health_check,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', health_check, name='health-check'),
    path('api/auth/register/', RegisterView.as_view(), name='auth-register'),
    path('api/auth/login/', LoginView.as_view(), name='auth-login'),
    path('api/auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='auth-refresh'),
    path('api/auth/me/', UserMeView.as_view(), name='auth-me'),
    path('api/admin/stats/', AdminStatsView.as_view(), name='admin-stats'),
    path('api/admin/users/', AdminUsersView.as_view(), name='admin-users'),
    path('api/admin/users/<int:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('api/admin/courses/', AdminCoursesView.as_view(), name='admin-courses'),
    path('api/admin/courses/<int:course_id>/', AdminCourseDetailView.as_view(), name='admin-course-detail'),
    path('api/admin/grades/', AdminGradesView.as_view(), name='admin-grades'),
    path('api/admin/grades/<int:grade_id>/', AdminGradeDetailView.as_view(), name='admin-grade-detail'),
]
