from django.contrib.auth import views as auth
from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', auth.LoginView.as_view(template_name='web/form.html', extra_context={'title': 'Вход'}), name='login'),
    path('logout/', auth.LogoutView.as_view(), name='logout'),
    path('register/', views.register, name='register'),
    path('notifications/', views.notifications, name='notifications'),
    path('join/', views.join, name='join'),
    path('join/<str:code>/', views.join, name='invite'),
    path('courses/<int:pk>/', views.course_page, name='course'),
    path('new-course/', views.edit, {'kind': 'course'}, name='course_new'),
    path('courses/<int:pk>/edit/', views.edit, {'kind': 'course'}, name='course_edit'),
    path('courses/<int:course_id>/add/<str:kind>/', views.edit, name='add'),
    path('courses/<int:course_id>/edit/<str:kind>/<int:pk>/', views.edit, name='change'),
    path('courses/<int:course_id>/assignments/<int:parent>/question/', views.edit, {'kind': 'question'}, name='q_add'),
    path('courses/<int:course_id>/assignments/<int:parent>/question/<int:pk>/', views.edit, {'kind': 'question'}, name='q_edit'),
    path('lessons/<int:pk>/done/', views.complete, name='complete'),
    path('assignments/<int:pk>/', views.assignment_page, name='assignment'),
    path('submissions/<int:pk>/grade/', views.grade, name='grade'),
    path('teacher/courses/<int:pk>/students', RedirectView.as_view(pattern_name='course')),
    path('media/<path:path>', views.media),
]
