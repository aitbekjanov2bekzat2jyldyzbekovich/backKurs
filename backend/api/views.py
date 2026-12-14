import json
from datetime import date, time
from decimal import Decimal
from secrets import token_urlsafe

from django.db import models, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    Assignment,
    Course,
    CourseInvite,
    CoursePlan,
    Enrollment,
    Grade,
    Lesson,
    LessonProgress,
    Notification,
    Question,
    Schedule,
    Submission,
    User,
)
from .permissions import IsAdmin, IsStudent, IsTeacherOrAdmin


class RegisterView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        password_confirm = request.data.get('password_confirm') or ''
        if not username or not password:
            return Response(
                {'detail': 'Username and password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if password != password_confirm:
            return Response(
                {'detail': 'Passwords do not match.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {'detail': 'A user with this username already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invite_code = str(request.data.get('invite_code') or '').strip()
        if not invite_code:
            return Response(
                {'detail': 'Регистрация доступна только по ссылке-приглашению.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        invite_error = invite_status_error(invite_code)
        if invite_error:
            return invite_error
        invite = CourseInvite.objects.select_related('course').get(code=invite_code)

        with transaction.atomic():
            if invite:
                invite = CourseInvite.objects.select_for_update().select_related('course').get(id=invite.id)
                invite_error = invite_status_error(invite.code)
                if invite_error:
                    return invite_error
            user = User.objects.create_user(
                username=username,
                password=password,
                email=(request.data.get('email') or '').strip(),
                first_name=(request.data.get('first_name') or '').strip(),
                last_name=(request.data.get('last_name') or '').strip(),
                role=User.Role.STUDENT,
            )
            if invite:
                Enrollment.objects.create(course=invite.course, student=user)
                invite.uses += 1
                invite.save(update_fields=('uses',))
                create_notification(
                    invite.course.teacher,
                    Notification.Event.COURSE_ENROLLED,
                    'Новый ученик на курсе',
                    f'{user.username} записался на курс «{invite.course.title}».',
                    f'/teacher/courses/{invite.course_id}/students',
                )
                create_notification(
                    user,
                    Notification.Event.COURSE_ENROLLED,
                    'Вы записаны на курс',
                    f'Вы успешно записались на курс «{invite.course.title}».',
                    f'/courses/{invite.course_id}',
                )

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'user': user_payload(user),
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        user = User.objects.filter(username__iexact=username).first()

        if user is None or not user.check_password(password):
            return Response(
                {'detail': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {'detail': 'This account has been blocked.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.is_superuser and (user.role != User.Role.ADMIN or not user.is_staff):
            user.role = User.Role.ADMIN
            user.is_staff = True
            user.save(update_fields=('role', 'is_staff'))

        create_notification(
            user,
            Notification.Event.LOGIN,
            'Вход выполнен',
            'Вы успешно вошли в аккаунт.',
            '/admin' if user.role == User.Role.ADMIN else '/dashboard',
        )
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': user_payload(user),
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        })


class LogoutView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {'detail': 'Refresh token is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(refresh_token).blacklist()
        except TokenError:
            return Response(
                {'detail': 'Invalid refresh token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({'detail': 'Logged out.'})


class UserMeView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response({'user': user_payload(request.user)})


def user_payload(user):
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'role': User.Role.ADMIN if user.is_superuser else user.role,
        'is_active': user.is_active,
    }


def create_notification(recipient, event, title, message, link=''):
    Notification.objects.create(
        recipient=recipient,
        event=event,
        title=title,
        message=message,
        link=link,
    )


def notify_course_students(course, event, title, message, link=''):
    enrollments = course.enrollments.filter(
        status=Enrollment.Status.ACTIVE,
    ).select_related('student')
    for enrollment in enrollments:
        create_notification(enrollment.student, event, title, message, link)


def notification_payload(notification):
    return {
        'id': notification.id,
        'event': notification.event,
        'title': notification.title,
        'message': notification.message,
        'link': notification.link,
        'is_read': notification.is_read,
        'created_at': notification.created_at.isoformat(),
    }


class UserNotificationsView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        notifications = Notification.objects.filter(
            recipient=request.user,
        ).order_by('-created_at', '-id')[:30]
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()
        return Response({
            'notifications': [notification_payload(item) for item in notifications],
            'unread_count': unread_count,
        })


class UserNotificationReadView(APIView):
    permission_classes = (IsAuthenticated,)

    def patch(self, request, notification_id):
        updated = Notification.objects.filter(
            id=notification_id,
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)
        if not updated and not Notification.objects.filter(
            id=notification_id,
            recipient=request.user,
        ).exists():
            return Response(
                {'detail': 'Уведомление не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({'detail': 'Уведомление прочитано.'})


class UserNotificationsReadAllView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)
        return Response({'detail': 'Все уведомления прочитаны.'})


class UserNotificationsClearView(APIView):
    permission_classes = (IsAuthenticated,)

    def delete(self, request):
        deleted_count, _ = Notification.objects.filter(
            recipient=request.user,
        ).delete()
        return Response({
            'detail': 'Уведомления очищены.',
            'deleted_count': deleted_count,
        })


def delete_expired_courses():
    today = timezone.localdate()
    return Course.objects.filter(
        end_date__isnull=False,
        end_date__lte=today,
    ).delete()[0]


class AdminStatsView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        delete_expired_courses()
        course_count = Course.objects.count()
        participant_count = Enrollment.objects.count()
        return Response({
            'users': User.objects.count(),
            'admins': User.objects.filter(role=User.Role.ADMIN).count(),
            'teachers': User.objects.filter(role=User.Role.TEACHER).count(),
            'students': User.objects.filter(role=User.Role.STUDENT).count(),
            'blocked_users': User.objects.filter(is_active=False).count(),
            'courses': Course.objects.count(),
            'blocked_courses': Course.objects.filter(is_blocked=True).count(),
            'grades': Grade.objects.count(),
            'average_participants': round(participant_count / course_count, 1) if course_count else 0,
        })


class AdminUsersView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        role = request.query_params.get('role')
        users = User.objects.all()
        if role in User.Role.values:
            users = users.filter(role=role)
        return Response([{
            **user_payload(user),
            'date_joined': user.date_joined.isoformat(),
            'is_staff': user.is_staff,
        } for user in users.order_by('-date_joined')])

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        role = request.data.get('role', User.Role.TEACHER)

        if not username or not password:
            return Response(
                {'detail': 'Username and password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if role not in User.Role.values:
            return Response(
                {'detail': 'Invalid role.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {'detail': 'A user with this username already exists.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.create_user(
            username=username,
            password=password,
            email=(request.data.get('email') or '').strip(),
            first_name=(request.data.get('first_name') or '').strip(),
            last_name=(request.data.get('last_name') or '').strip(),
            role=role,
        )
        return Response(user_payload(user), status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    permission_classes = (IsAdmin,)

    def patch(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'role' in request.data:
            role = request.data['role']
            if role not in User.Role.values:
                return Response(
                    {'detail': 'Invalid role.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.role = role
        if 'is_active' in request.data:
            if user.id == request.user.id and not bool(request.data['is_active']):
                return Response(
                    {'detail': 'You cannot block your own account.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.is_active = bool(request.data['is_active'])

        user.save()
        return Response(user_payload(user))

    def delete(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)
        if user.id == request.user.id:
            return Response(
                {'detail': 'You cannot delete your own account.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def course_payload(course, request=None):
    cover = None
    if course.cover:
        cover = request.build_absolute_uri(course.cover.url) if request else course.cover.url
    return {
        'id': course.id,
        'title': course.title,
        'description': course.description,
        'cover': cover,
        'start_date': course.start_date.isoformat() if course.start_date else None,
        'end_date': course.end_date.isoformat() if course.end_date else None,
        'format': course.format,
        'address': course.address,
        'is_blocked': course.is_blocked,
        'created_at': course.created_at.isoformat(),
        'updated_at': course.updated_at.isoformat(),
        'teacher': {
            'id': course.teacher.id,
            'username': course.teacher.username,
        },
    }


def invite_status_error(code):
    try:
        invite = CourseInvite.objects.select_related('course').get(code=code)
    except CourseInvite.DoesNotExist:
        return Response(
            {'detail': 'Приглашение не найдено.'},
            status=status.HTTP_404_NOT_FOUND,
        )
    if invite.course.is_blocked:
        return Response(
            {'detail': 'Курс заблокирован.'},
            status=status.HTTP_403_FORBIDDEN,
        )
    if not invite.is_active:
        return Response(
            {'detail': 'Приглашение деактивировано.'},
            status=status.HTTP_410_GONE,
        )
    if invite.expires_at and invite.expires_at <= timezone.now():
        return Response(
            {'detail': 'Срок действия приглашения истёк.'},
            status=status.HTTP_410_GONE,
        )
    if invite.max_uses is not None and invite.uses >= invite.max_uses:
        return Response(
            {'detail': 'Лимит использований приглашения исчерпан.'},
            status=status.HTTP_410_GONE,
        )
    return None


def invite_payload(invite, request=None):
    course = invite.course
    return {
        'code': invite.code,
        'url': request.build_absolute_uri(f'/invite/{invite.code}') if request else f'/invite/{invite.code}',
        'is_active': invite.is_active,
        'expires_at': invite.expires_at.isoformat() if invite.expires_at else None,
        'max_uses': invite.max_uses,
        'uses': invite.uses,
        'course': course_payload(course, request),
    }


class InviteInfoView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request, code):
        error = invite_status_error(code)
        if error:
            return error
        invite = CourseInvite.objects.select_related('course').get(code=code)
        return Response(invite_payload(invite, request))


class InviteJoinView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, code):
        if request.user.role not in (User.Role.STUDENT, User.Role.ADMIN):
            return Response(
                {'detail': 'Присоединиться к курсу может ученик.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        error = invite_status_error(code)
        if error:
            return error

        with transaction.atomic():
            invite = CourseInvite.objects.select_for_update().select_related('course').get(code=code)
            error = invite_status_error(code)
            if error:
                return error
            enrollment, created = Enrollment.objects.get_or_create(
                course=invite.course,
                student=request.user,
            )
            if created:
                invite.uses += 1
                invite.save(update_fields=('uses',))
                create_notification(
                    invite.course.teacher,
                    Notification.Event.COURSE_ENROLLED,
                    'Новый ученик на курсе',
                    f'{request.user.username} записался на курс «{invite.course.title}».',
                    f'/teacher/courses/{invite.course_id}/students',
                )
                create_notification(
                    request.user,
                    Notification.Event.COURSE_ENROLLED,
                    'Вы записаны на курс',
                    f'Вы успешно записались на курс «{invite.course.title}».',
                    f'/courses/{invite.course_id}',
                )
        return Response({
            'detail': 'Вы добавлены на курс.' if created else 'Вы уже записаны на этот курс.',
            'course': course_payload(invite.course, request),
        })


class TeacherCourseInvitesView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def get(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        invites = course.invites.select_related('course').order_by('-created_at')
        return Response([invite_payload(invite, request) for invite in invites])

    def post(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error

        expires_at = None
        expires_raw = str(request.data.get('expires_at') or '').strip()
        if expires_raw:
            expires_at = parse_datetime(expires_raw)
            if expires_at is None:
                return Response(
                    {'detail': 'Неверный формат срока действия.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if timezone.is_naive(expires_at):
                expires_at = timezone.make_aware(expires_at, timezone.get_current_timezone())
            if expires_at <= timezone.now():
                return Response(
                    {'detail': 'Срок действия должен быть в будущем.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        max_uses = request.data.get('max_uses')
        if max_uses in ('', None):
            max_uses = None
        else:
            try:
                max_uses = int(max_uses)
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Лимит использований должен быть числом.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if max_uses < 1:
                return Response(
                    {'detail': 'Лимит использований должен быть больше нуля.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        invite = CourseInvite.objects.create(
            course=course,
            code=token_urlsafe(18),
            created_by=request.user,
            expires_at=expires_at,
            max_uses=max_uses,
        )
        return Response(invite_payload(invite, request), status=status.HTTP_201_CREATED)


class TeacherCourseInviteDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def patch(self, request, course_id, code):
        try:
            invite = CourseInvite.objects.select_related('course').get(
                course_id=course_id,
                code=code,
            )
        except CourseInvite.DoesNotExist:
            return Response(
                {'detail': 'Приглашение не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if invite.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return Response(
                {'detail': 'У вас нет доступа к этому приглашению.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if 'is_active' in request.data:
            invite.is_active = bool(request.data['is_active'])
            invite.save(update_fields=('is_active',))
        return Response(invite_payload(invite, request))


def parse_course_dates(request):
    start_raw = request.data.get('start_date') or None
    end_raw = request.data.get('end_date') or None
    try:
        start_date = date.fromisoformat(start_raw) if start_raw else None
        end_date = date.fromisoformat(end_raw) if end_raw else None
    except ValueError:
        return None, None, Response(
            {'detail': 'Даты должны быть в формате ГГГГ-ММ-ДД.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if start_date and end_date and end_date < start_date:
        return None, None, Response(
            {'detail': 'Дата окончания не может быть раньше даты начала.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return start_date, end_date, None


class TeacherCoursesView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get(self, request):
        courses = Course.objects.filter(teacher=request.user).select_related('teacher')
        return Response([course_payload(course, request) for course in courses])

    def post(self, request):
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response(
                {'detail': 'Укажите название курса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        course_format = str(request.data.get('format') or Course.Format.ONLINE)
        if course_format not in Course.Format.values:
            return Response(
                {'detail': 'Недопустимый формат курса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        address = str(request.data.get('address') or '').strip()
        if course_format == Course.Format.OFFLINE and not address:
            return Response(
                {'detail': 'Укажите адрес проведения офлайн-курса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        start_date, end_date, error = parse_course_dates(request)
        if error:
            return error

        course = Course.objects.create(
            title=title,
            description=str(request.data.get('description') or '').strip(),
            cover=request.FILES.get('cover'),
            start_date=start_date,
            end_date=end_date,
            format=course_format,
            address=address if course_format == Course.Format.OFFLINE else '',
            teacher=request.user,
        )
        return Response(course_payload(course, request), status=status.HTTP_201_CREATED)


class TeacherCourseDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.select_related('teacher').get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def patch(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error

        if 'title' in request.data:
            title = str(request.data['title']).strip()
            if not title:
                return Response(
                    {'detail': 'Название курса не может быть пустым.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            course.title = title
        if 'description' in request.data:
            course.description = str(request.data['description']).strip()
        if 'format' in request.data:
            course_format = str(request.data['format'])
            if course_format not in Course.Format.values:
                return Response(
                    {'detail': 'Недопустимый формат курса.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            course.format = course_format
        if 'address' in request.data:
            course.address = str(request.data['address']).strip()
        if course.format == Course.Format.OFFLINE and not course.address:
            return Response(
                {'detail': 'Укажите адрес проведения офлайн-курса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if course.format == Course.Format.ONLINE:
            course.address = ''

        if 'start_date' in request.data or 'end_date' in request.data:
            start_source = request.data.get('start_date', course.start_date.isoformat() if course.start_date else '')
            end_source = request.data.get('end_date', course.end_date.isoformat() if course.end_date else '')
            start_date, end_date, date_error = parse_course_dates(type('DatesRequest', (), {'data': {
                'start_date': start_source,
                'end_date': end_source,
            }})())
            if date_error:
                return date_error
            course.start_date = start_date
            course.end_date = end_date

        if 'cover' in request.FILES:
            course.cover = request.FILES['cover']

        course.save()
        return Response(course_payload(course, request))

    def delete(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        course.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TeacherCourseStudentsView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get(self, request, course_id):
        course = Course.objects.filter(id=course_id).first()
        if course is None:
            return Response({'detail': 'Курс не найден.'}, status=status.HTTP_404_NOT_FOUND)
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        enrollments = Enrollment.objects.filter(
            course=course,
            status=Enrollment.Status.ACTIVE,
        ).select_related('student').order_by('-joined_at')
        return Response([{
            'id': enrollment.student_id,
            'username': enrollment.student.username,
            'first_name': enrollment.student.first_name,
            'last_name': enrollment.student.last_name,
            'email': enrollment.student.email,
            'joined_at': enrollment.joined_at.isoformat(),
        } for enrollment in enrollments])


def lesson_payload(lesson, request=None, student=None):
    pdf = None
    if lesson.pdf:
        pdf = request.build_absolute_uri(lesson.pdf.url) if request else lesson.pdf.url
    completed = False
    if student:
        completed = lesson.progress.filter(student=student).exists()
    return {
        'id': lesson.id,
        'course': lesson.course_id,
        'title': lesson.title,
        'content': lesson.content,
        'pdf': pdf,
        'order': lesson.order,
        'completed': completed,
        'created_at': lesson.created_at.isoformat(),
        'updated_at': lesson.updated_at.isoformat(),
    }


def validate_lesson_pdf(upload):
    if not upload:
        return None
    name = (upload.name or '').lower()
    content_type = getattr(upload, 'content_type', '')
    if not name.endswith('.pdf') and content_type != 'application/pdf':
        return Response(
            {'detail': 'Можно загружать только PDF-файлы.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return None


class TeacherCourseLessonsView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def get(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        lessons = course.lessons.all()
        return Response([lesson_payload(lesson, request) for lesson in lessons])

    def post(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response(
                {'detail': 'Укажите название урока.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            order = int(request.data.get('order') or course.lessons.count() + 1)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Номер урока должен быть числом.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order < 1:
            return Response(
                {'detail': 'Номер урока должен быть больше нуля.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        pdf_error = validate_lesson_pdf(request.FILES.get('pdf'))
        if pdf_error:
            return pdf_error

        with transaction.atomic():
            for existing in course.lessons.filter(order__gte=order).order_by('-order'):
                existing.order += 1
                existing.save(update_fields=('order',))
            lesson = Lesson.objects.create(
                course=course,
                title=title,
                content=str(request.data.get('content') or '').strip(),
                pdf=request.FILES.get('pdf'),
                order=order,
            )
        notify_course_students(
            course,
            Notification.Event.LESSON_UPDATED,
            'Добавлен новый урок',
            f'В курсе «{course.title}» добавлен урок «{lesson.title}».',
            f'/courses/{course.id}',
        )
        return Response(lesson_payload(lesson, request), status=status.HTTP_201_CREATED)


class TeacherLessonDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_lesson(self, request, lesson_id):
        try:
            lesson = Lesson.objects.select_related('course').get(id=lesson_id)
        except Lesson.DoesNotExist:
            return None, Response(
                {'detail': 'Урок не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if lesson.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому уроку.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return lesson, None

    def patch(self, request, lesson_id):
        lesson, error = self.get_lesson(request, lesson_id)
        if error:
            return error
        original_values = (
            lesson.title,
            lesson.content,
            lesson.order,
            lesson.pdf.name if lesson.pdf else None,
        )
        if 'title' in request.data:
            title = str(request.data['title']).strip()
            if not title:
                return Response(
                    {'detail': 'Название урока не может быть пустым.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            lesson.title = title
        if 'content' in request.data:
            lesson.content = str(request.data['content']).strip()

        if 'order' in request.data:
            try:
                new_order = int(request.data['order'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Номер урока должен быть числом.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if new_order < 1:
                return Response(
                    {'detail': 'Номер урока должен быть больше нуля.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            old_order = lesson.order
            if new_order != old_order:
                with transaction.atomic():
                    lesson.order = new_order + 100000
                    lesson.save(update_fields=('order',))
                    if new_order < old_order:
                        affected = lesson.course.lessons.filter(
                            order__gte=new_order,
                            order__lt=old_order,
                        ).order_by('-order')
                        for existing in affected:
                            existing.order += 1
                            existing.save(update_fields=('order',))
                    else:
                        affected = lesson.course.lessons.filter(
                            order__gt=old_order,
                            order__lte=new_order,
                        ).order_by('order')
                        for existing in affected:
                            existing.order -= 1
                            existing.save(update_fields=('order',))
                    lesson.order = new_order

        pdf_error = validate_lesson_pdf(request.FILES.get('pdf'))
        if pdf_error:
            return pdf_error
        if 'pdf' in request.FILES:
            lesson.pdf = request.FILES['pdf']
        if str(request.data.get('remove_pdf') or '').lower() in ('true', '1', 'yes'):
            if lesson.pdf:
                lesson.pdf.delete(save=False)
            lesson.pdf = None
        lesson.save()
        updated_values = (
            lesson.title,
            lesson.content,
            lesson.order,
            lesson.pdf.name if lesson.pdf else None,
        )
        if updated_values != original_values:
            notify_course_students(
            lesson.course,
            Notification.Event.LESSON_UPDATED,
            'Урок обновлён',
            f'В курсе «{lesson.course.title}» обновлён урок «{lesson.title}».',
            f'/courses/{lesson.course_id}',
            )
        return Response(lesson_payload(lesson, request))

    def delete(self, request, lesson_id):
        lesson, error = self.get_lesson(request, lesson_id)
        if error:
            return error
        old_order = lesson.order
        for existing in lesson.course.lessons.filter(order__gt=old_order).order_by('order'):
            existing.order -= 1
            existing.save(update_fields=('order',))
        if lesson.pdf:
            lesson.pdf.delete(save=False)
        lesson.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentCoursesView(APIView):
    permission_classes = (IsStudent,)

    def get(self, request):
        courses = Course.objects.filter(
            enrollments__student=request.user,
            enrollments__status=Enrollment.Status.ACTIVE,
        ).select_related('teacher').distinct()
        return Response([course_payload(course, request) for course in courses])


class CourseLessonsView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, course_id):
        try:
            course = Course.objects.select_related('teacher').get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if request.user.role not in (User.Role.ADMIN,):
            enrolled = course.enrollments.filter(
                student=request.user,
                status=Enrollment.Status.ACTIVE,
            ).exists()
            if not enrolled and course.teacher_id != request.user.id:
                return Response(
                    {'detail': 'Вы не записаны на этот курс.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
        student = request.user if request.user.role == User.Role.STUDENT else None
        return Response([
            lesson_payload(lesson, request, student)
            for lesson in course.lessons.all()
        ])


class LessonProgressView(APIView):
    permission_classes = (IsStudent,)

    def post(self, request, lesson_id):
        try:
            lesson = Lesson.objects.select_related('course').get(id=lesson_id)
        except Lesson.DoesNotExist:
            return Response(
                {'detail': 'Урок не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        enrolled = lesson.course.enrollments.filter(
            student=request.user,
            status=Enrollment.Status.ACTIVE,
        ).exists()
        if not enrolled:
            return Response(
                {'detail': 'Вы не записаны на этот курс.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        progress, created = LessonProgress.objects.get_or_create(
            lesson=lesson,
            student=request.user,
        )
        return Response(lesson_payload(lesson, request, request.user), status=200)


def plan_payload(plan):
    return {
        'id': plan.id,
        'course': plan.course_id,
        'title': plan.title,
        'description': plan.description,
        'start_date': plan.start_date.isoformat() if plan.start_date else None,
        'end_date': plan.end_date.isoformat() if plan.end_date else None,
        'order': plan.order,
    }


def schedule_payload(schedule):
    return {
        'id': schedule.id,
        'course': schedule.course_id,
        'lesson': schedule.lesson_id,
        'title': schedule.title,
        'date': schedule.date.isoformat(),
        'start_time': schedule.start_time.isoformat(),
        'end_time': schedule.end_time.isoformat(),
        'location': schedule.location,
        'online_link': schedule.online_link,
    }


def parse_optional_date(value, field_name):
    if value in ('', None):
        return None, None
    try:
        return date.fromisoformat(str(value)), None
    except ValueError:
        return None, Response(
            {'detail': f'Поле «{field_name}» должно быть в формате ГГГГ-ММ-ДД.'},
            status=status.HTTP_400_BAD_REQUEST,
        )


def course_access_error(request, course):
    if request.user.role == User.Role.ADMIN:
        return None
    if course.teacher_id == request.user.id:
        return None
    if course.enrollments.filter(
        student=request.user,
        status=Enrollment.Status.ACTIVE,
    ).exists():
        return None
    return Response(
        {'detail': 'У вас нет доступа к этому курсу.'},
        status=status.HTTP_403_FORBIDDEN,
    )


class TeacherCoursePlansView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def get(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        return Response([plan_payload(plan) for plan in course.plans.all()])

    def post(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response(
                {'detail': 'Укажите название темы плана.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            order = int(request.data.get('order') or course.plans.count() + 1)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Порядок темы должен быть числом.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        start_date, error = parse_optional_date(request.data.get('start_date'), 'Дата начала')
        if error:
            return error
        end_date, error = parse_optional_date(request.data.get('end_date'), 'Дата окончания')
        if error:
            return error
        if start_date and end_date and end_date < start_date:
            return Response(
                {'detail': 'Дата окончания не может быть раньше даты начала.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        plan = CoursePlan.objects.create(
            course=course,
            title=title,
            description=str(request.data.get('description') or '').strip(),
            start_date=start_date,
            end_date=end_date,
            order=order,
        )
        return Response(plan_payload(plan), status=status.HTTP_201_CREATED)


class TeacherCoursePlanDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_plan(self, request, course_id, plan_id):
        try:
            plan = CoursePlan.objects.select_related('course').get(id=plan_id, course_id=course_id)
        except CoursePlan.DoesNotExist:
            return None, Response(
                {'detail': 'Тема плана не найдена.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if plan.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому плану.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return plan, None

    def patch(self, request, course_id, plan_id):
        plan, error = self.get_plan(request, course_id, plan_id)
        if error:
            return error
        if 'title' in request.data:
            title = str(request.data['title']).strip()
            if not title:
                return Response(
                    {'detail': 'Название темы не может быть пустым.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            plan.title = title
        if 'description' in request.data:
            plan.description = str(request.data['description']).strip()
        if 'order' in request.data:
            try:
                plan.order = int(request.data['order'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Порядок темы должен быть числом.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if 'start_date' in request.data:
            plan.start_date, error = parse_optional_date(request.data['start_date'], 'Дата начала')
            if error:
                return error
        if 'end_date' in request.data:
            plan.end_date, error = parse_optional_date(request.data['end_date'], 'Дата окончания')
            if error:
                return error
        if plan.start_date and plan.end_date and plan.end_date < plan.start_date:
            return Response(
                {'detail': 'Дата окончания не может быть раньше даты начала.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        plan.save()
        return Response(plan_payload(plan))

    def delete(self, request, course_id, plan_id):
        plan, error = self.get_plan(request, course_id, plan_id)
        if error:
            return error
        plan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CoursePlanView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        error = course_access_error(request, course)
        if error:
            return error
        return Response([plan_payload(plan) for plan in course.plans.all()])


class TeacherCourseScheduleView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def get(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        return Response([schedule_payload(item) for item in course.schedule.all()])

    def post(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response(
                {'detail': 'Укажите название занятия.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            event_date = date.fromisoformat(str(request.data.get('date') or ''))
            start_time = time.fromisoformat(str(request.data.get('start_time') or ''))
            end_time = time.fromisoformat(str(request.data.get('end_time') or ''))
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Укажите дату и время в формате ГГГГ-ММ-ДД и ЧЧ:ММ.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if end_time <= start_time:
            return Response(
                {'detail': 'Время окончания должно быть позже времени начала.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        lesson = None
        if request.data.get('lesson'):
            try:
                lesson_id = int(request.data['lesson'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Некорректный идентификатор урока.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            lesson = course.lessons.filter(id=lesson_id).first()
            if not lesson:
                return Response(
                    {'detail': 'Урок не найден в этом курсе.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
        item = Schedule.objects.create(
            course=course,
            lesson=lesson,
            title=title,
            date=event_date,
            start_time=start_time,
            end_time=end_time,
            location=str(request.data.get('location') or '').strip(),
            online_link=str(request.data.get('online_link') or '').strip(),
        )
        return Response(schedule_payload(item), status=status.HTTP_201_CREATED)


class TeacherCourseScheduleDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_item(self, request, course_id, schedule_id):
        try:
            item = Schedule.objects.select_related('course').get(id=schedule_id, course_id=course_id)
        except Schedule.DoesNotExist:
            return None, Response(
                {'detail': 'Занятие не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if item.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому расписанию.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return item, None

    def patch(self, request, course_id, schedule_id):
        item, error = self.get_item(request, course_id, schedule_id)
        if error:
            return error
        if 'title' in request.data:
            title = str(request.data['title']).strip()
            if not title:
                return Response(
                    {'detail': 'Название занятия не может быть пустым.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            item.title = title
        if 'date' in request.data:
            try:
                item.date = date.fromisoformat(str(request.data['date']))
            except ValueError:
                return Response(
                    {'detail': 'Дата должна быть в формате ГГГГ-ММ-ДД.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if 'start_time' in request.data:
            try:
                item.start_time = time.fromisoformat(str(request.data['start_time']))
            except ValueError:
                return Response(
                    {'detail': 'Время начала должно быть в формате ЧЧ:ММ.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if 'end_time' in request.data:
            try:
                item.end_time = time.fromisoformat(str(request.data['end_time']))
            except ValueError:
                return Response(
                    {'detail': 'Время окончания должно быть в формате ЧЧ:ММ.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if item.end_time <= item.start_time:
            return Response(
                {'detail': 'Время окончания должно быть позже времени начала.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if 'location' in request.data:
            item.location = str(request.data['location']).strip()
        if 'online_link' in request.data:
            item.online_link = str(request.data['online_link']).strip()
        if 'lesson' in request.data:
            lesson_id = request.data['lesson']
            if lesson_id in ('', None):
                item.lesson = None
            else:
                try:
                    lesson_id = int(lesson_id)
                except (TypeError, ValueError):
                    return Response(
                        {'detail': 'Некорректный идентификатор урока.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                lesson = item.course.lessons.filter(id=lesson_id).first()
                if not lesson:
                    return Response(
                        {'detail': 'Урок не найден в этом курсе.'},
                        status=status.HTTP_404_NOT_FOUND,
                    )
                item.lesson = lesson
        item.save()
        return Response(schedule_payload(item))

    def delete(self, request, course_id, schedule_id):
        item, error = self.get_item(request, course_id, schedule_id)
        if error:
            return error
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CourseScheduleView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        error = course_access_error(request, course)
        if error:
            return error
        return Response([schedule_payload(item) for item in course.schedule.all()])


def assignment_payload(assignment):
    questions = [{
        'id': question.id,
        'text': question.text,
        'question_type': question.question_type,
        'choices': question.choices,
        'correct_answer': question.correct_answer,
        'points': question.points,
        'order': question.order,
    } for question in assignment.questions.all()]
    return {
        'id': assignment.id,
        'course': assignment.course_id,
        'lesson': assignment.lesson_id,
        'title': assignment.title,
        'description': assignment.description,
        'is_test': assignment.is_test,
        'due_date': assignment.due_date.isoformat() if assignment.due_date else None,
        'max_score': assignment.max_score,
        'questions': questions,
    }


def parse_due_date(value):
    if value in ('', None):
        return None, None
    due_date = parse_datetime(str(value))
    if due_date is None:
        return None, Response(
            {'detail': 'Неверный формат срока сдачи.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if timezone.is_naive(due_date):
        due_date = timezone.make_aware(due_date, timezone.get_current_timezone())
    return due_date, None


class TeacherCourseAssignmentsView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_course(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return None, Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return course, None

    def get(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        return Response([
            assignment_payload(assignment)
            for assignment in course.assignments.prefetch_related('questions')
        ])

    def post(self, request, course_id):
        course, error = self.get_course(request, course_id)
        if error:
            return error
        title = str(request.data.get('title') or '').strip()
        if not title:
            return Response(
                {'detail': 'Укажите название задания.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            max_score = int(request.data.get('max_score') or 100)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Максимальный балл должен быть числом.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if max_score < 1:
            return Response(
                {'detail': 'Максимальный балл должен быть больше нуля.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        due_date, error = parse_due_date(request.data.get('due_date'))
        if error:
            return error
        lesson = None
        if request.data.get('lesson'):
            try:
                lesson_id = int(request.data['lesson'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Некорректный идентификатор урока.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            lesson = course.lessons.filter(id=lesson_id).first()
            if not lesson:
                return Response(
                    {'detail': 'Урок не найден в этом курсе.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
        assignment = Assignment.objects.create(
            course=course,
            lesson=lesson,
            title=title,
            description=str(request.data.get('description') or '').strip(),
            is_test=str(request.data.get('is_test')).lower() in ('true', '1', 'yes'),
            due_date=due_date,
            max_score=max_score,
        )
        return Response(assignment_payload(assignment), status=status.HTTP_201_CREATED)


class TeacherAssignmentDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_assignment(self, request, course_id, assignment_id):
        try:
            assignment = Assignment.objects.select_related('course').get(
                id=assignment_id,
                course_id=course_id,
            )
        except Assignment.DoesNotExist:
            return None, Response(
                {'detail': 'Задание не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if assignment.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому заданию.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return assignment, None

    def patch(self, request, course_id, assignment_id):
        assignment, error = self.get_assignment(request, course_id, assignment_id)
        if error:
            return error
        if 'title' in request.data:
            title = str(request.data['title']).strip()
            if not title:
                return Response(
                    {'detail': 'Название задания не может быть пустым.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            assignment.title = title
        if 'description' in request.data:
            assignment.description = str(request.data['description']).strip()
        if 'is_test' in request.data:
            assignment.is_test = str(request.data['is_test']).lower() in ('true', '1', 'yes')
        if 'max_score' in request.data:
            try:
                assignment.max_score = int(request.data['max_score'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Максимальный балл должен быть числом.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if assignment.max_score < 1:
                return Response(
                    {'detail': 'Максимальный балл должен быть больше нуля.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if 'due_date' in request.data:
            assignment.due_date, error = parse_due_date(request.data['due_date'])
            if error:
                return error
        if 'lesson' in request.data:
            lesson_id = request.data['lesson']
            if lesson_id in ('', None):
                assignment.lesson = None
            else:
                try:
                    lesson_id = int(lesson_id)
                except (TypeError, ValueError):
                    return Response(
                        {'detail': 'Некорректный идентификатор урока.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                lesson = assignment.course.lessons.filter(id=lesson_id).first()
                if not lesson:
                    return Response(
                        {'detail': 'Урок не найден в этом курсе.'},
                        status=status.HTTP_404_NOT_FOUND,
                    )
                assignment.lesson = lesson
        assignment.save()
        return Response(assignment_payload(assignment))

    def delete(self, request, course_id, assignment_id):
        assignment, error = self.get_assignment(request, course_id, assignment_id)
        if error:
            return error
        assignment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TeacherAssignmentQuestionsView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_assignment(self, request, course_id, assignment_id):
        try:
            assignment = Assignment.objects.select_related('course').get(
                id=assignment_id,
                course_id=course_id,
            )
        except Assignment.DoesNotExist:
            return None, Response(
                {'detail': 'Задание не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if assignment.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому тесту.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return assignment, None

    def post(self, request, course_id, assignment_id):
        assignment, error = self.get_assignment(request, course_id, assignment_id)
        if error:
            return error
        text = str(request.data.get('text') or '').strip()
        if not text:
            return Response(
                {'detail': 'Укажите текст вопроса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        question_type = str(request.data.get('question_type') or Question.QuestionType.TEXT)
        if question_type not in Question.QuestionType.values:
            return Response(
                {'detail': 'Некорректный тип вопроса.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        choices = request.data.get('choices') or []
        if isinstance(choices, str):
            choices = [item.strip() for item in choices.split('\n') if item.strip()]
        if question_type in (Question.QuestionType.SINGLE, Question.QuestionType.MULTIPLE) and not choices:
            return Response(
                {'detail': 'Добавьте варианты ответа.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            points = int(request.data.get('points') or 1)
            order = int(request.data.get('order') or assignment.questions.count() + 1)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Баллы и порядок должны быть числами.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if points < 1 or order < 1:
            return Response(
                {'detail': 'Баллы и порядок должны быть больше нуля.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        correct_answer = request.data.get('correct_answer')
        if isinstance(correct_answer, str) and question_type == Question.QuestionType.MULTIPLE:
            correct_answer = [item.strip() for item in correct_answer.split('\n') if item.strip()]
        question = Question.objects.create(
            assignment=assignment,
            text=text,
            question_type=question_type,
            choices=choices if isinstance(choices, list) else [],
            correct_answer=correct_answer,
            points=points,
            order=order,
        )
        return Response(assignment_payload(assignment), status=status.HTTP_201_CREATED)


class TeacherQuestionDetailView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get_question(self, request, course_id, assignment_id, question_id):
        try:
            question = Question.objects.select_related('assignment', 'assignment__course').get(
                id=question_id,
                assignment_id=assignment_id,
                assignment__course_id=course_id,
            )
        except Question.DoesNotExist:
            return None, Response(
                {'detail': 'Вопрос не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if question.assignment.course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return None, Response(
                {'detail': 'У вас нет доступа к этому вопросу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return question, None

    def delete(self, request, course_id, assignment_id, question_id):
        question, error = self.get_question(request, course_id, assignment_id, question_id)
        if error:
            return error
        assignment = question.assignment
        question.delete()
        return Response(assignment_payload(assignment), status=status.HTTP_200_OK)


def student_assignment_payload(assignment, submission=None, request=None):
    file_url = None
    if submission and submission.file:
        file_url = request.build_absolute_uri(submission.file.url) if request else submission.file.url
    grade = None
    if submission:
        try:
            grade = {
                'score': str(submission.grade.score),
                'feedback': submission.grade.feedback,
                'graded_at': submission.grade.graded_at.isoformat(),
            }
        except Grade.DoesNotExist:
            grade = None
    questions = []
    if assignment.is_test:
        questions = [{
            'id': question.id,
            'text': question.text,
            'question_type': question.question_type,
            'choices': question.choices,
            'points': question.points,
            'order': question.order,
        } for question in assignment.questions.all()]
    return {
        'id': assignment.id,
        'course': assignment.course_id,
        'lesson': assignment.lesson_id,
        'title': assignment.title,
        'description': assignment.description,
        'is_test': assignment.is_test,
        'due_date': assignment.due_date.isoformat() if assignment.due_date else None,
        'max_score': assignment.max_score,
        'questions': questions,
        'submission': None if submission is None else {
            'id': submission.id,
            'status': submission.status,
            'answer': submission.answer,
            'answers': submission.answers,
            'file': file_url,
            'submitted_at': submission.submitted_at.isoformat(),
            'grade': grade,
        },
    }


class StudentCourseAssignmentsView(APIView):
    permission_classes = (IsStudent,)

    def get(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        enrolled = course.enrollments.filter(
            student=request.user,
            status=Enrollment.Status.ACTIVE,
        ).exists()
        if not enrolled:
            return Response(
                {'detail': 'Вы не записаны на этот курс.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        submissions = Submission.objects.filter(
            assignment__course=course,
            student=request.user,
        ).select_related('grade').select_related('assignment')
        by_assignment = {submission.assignment_id: submission for submission in submissions}
        assignments = course.assignments.prefetch_related('questions').all()
        return Response([
            student_assignment_payload(
                assignment,
                by_assignment.get(assignment.id),
                request,
            )
            for assignment in assignments
        ])


class StudentAssignmentSubmitView(APIView):
    permission_classes = (IsStudent,)

    def post(self, request, course_id, assignment_id):
        try:
            assignment = Assignment.objects.select_related('course').get(
                id=assignment_id,
                course_id=course_id,
            )
        except Assignment.DoesNotExist:
            return Response(
                {'detail': 'Задание не найдено.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        enrolled = assignment.course.enrollments.filter(
            student=request.user,
            status=Enrollment.Status.ACTIVE,
        ).exists()
        if not enrolled:
            return Response(
                {'detail': 'Вы не записаны на этот курс.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if assignment.due_date and assignment.due_date < timezone.now():
            return Response(
                {'detail': 'Срок сдачи задания истёк.'},
                status=status.HTTP_410_GONE,
            )

        answers = request.data.get('answers') or {}
        if isinstance(answers, str):
            try:
                answers = json.loads(answers)
            except json.JSONDecodeError:
                return Response(
                    {'detail': 'Некорректный формат ответов.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if not isinstance(answers, dict):
            answers = {}

        answer = str(request.data.get('answer') or '').strip()
        uploaded_file = request.FILES.get('file')
        if not answer and not uploaded_file and not answers:
            return Response(
                {'detail': 'Добавьте ответ или файл.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        submission, created = Submission.objects.get_or_create(
            assignment=assignment,
            student=request.user,
            defaults={
                'answer': answer,
                'answers': answers,
                'status': Submission.Status.SUBMITTED,
            },
        )
        if not created and submission.status == Submission.Status.GRADED:
            return Response(
                {'detail': 'Проверенную работу нельзя отправить повторно.'},
                status=status.HTTP_409_CONFLICT,
            )
        submission.answer = answer
        submission.answers = answers
        submission.status = Submission.Status.SUBMITTED
        if uploaded_file:
            submission.file = uploaded_file
        submission.submitted_at = timezone.now()
        submission.save()

        create_notification(
            assignment.course.teacher,
            Notification.Event.SUBMISSION_SUBMITTED,
            'Получена новая работа',
            f'{request.user.username} отправил работу «{assignment.title}» по курсу «{assignment.course.title}».',
            f'/teacher/courses/{assignment.course_id}/students',
        )

        if assignment.is_test:
            score = Decimal('0')
            for question in assignment.questions.all():
                value = answers.get(str(question.id))
                correct = question.correct_answer
                if question.question_type == Question.QuestionType.SINGLE:
                    matches = str(value or '') == str(correct or '')
                elif question.question_type == Question.QuestionType.MULTIPLE:
                    if isinstance(correct, list):
                        correct_values = set(str(item) for item in correct)
                    else:
                        correct_values = {str(correct or '')}
                    if isinstance(value, list):
                        answer_values = set(str(item) for item in value)
                    else:
                        answer_values = {str(value or '')} if value not in (None, '') else set()
                    matches = answer_values == correct_values
                else:
                    matches = str(value or '').strip().lower() == str(correct or '').strip().lower()
                if matches:
                    score += Decimal(str(question.points))
            if score > Decimal(str(assignment.max_score)):
                score = Decimal(str(assignment.max_score))
            grade, _ = Grade.objects.update_or_create(
                submission=submission,
                defaults={
                    'score': score,
                    'feedback': '',
                    'graded_by': assignment.course.teacher,
                },
            )
            submission.status = Submission.Status.GRADED
            submission.save(update_fields=('status',))
            create_notification(
                request.user,
                Notification.Event.SUBMISSION_GRADED,
                'Тест проверен',
                f'Ваш результат за тест «{assignment.title}»: {score} из {assignment.max_score}.',
                f'/courses/{assignment.course_id}',
            )

        return Response(
            student_assignment_payload(assignment, submission, request),
            status=status.HTTP_200_OK,
        )


def submission_payload(submission, request=None):
    file_url = None
    if submission.file:
        file_url = request.build_absolute_uri(submission.file.url) if request else submission.file.url
    grade = None
    try:
        grade = {
            'score': str(submission.grade.score),
            'feedback': submission.grade.feedback,
            'graded_at': submission.grade.graded_at.isoformat(),
        }
    except Grade.DoesNotExist:
        grade = None
    return {
        'id': submission.id,
        'status': submission.status,
        'answer': submission.answer,
        'answers': submission.answers,
        'file': file_url,
        'submitted_at': submission.submitted_at.isoformat(),
        'student': {
            'id': submission.student.id,
            'username': submission.student.username,
        },
        'assignment': {
            'id': submission.assignment.id,
            'title': submission.assignment.title,
            'is_test': submission.assignment.is_test,
            'max_score': submission.assignment.max_score,
        },
        'grade': grade,
    }


class TeacherCourseSubmissionsView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def get(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return Response(
                {'detail': 'У вас нет доступа к этому курсу.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        submissions = Submission.objects.filter(
            assignment__course=course,
        ).select_related(
            'student',
            'assignment',
            'grade',
        ).order_by('-submitted_at')
        return Response([submission_payload(submission, request) for submission in submissions])


class TeacherSubmissionGradeView(APIView):
    permission_classes = (IsTeacherOrAdmin,)

    def patch(self, request, submission_id):
        try:
            submission = Submission.objects.select_related(
                'assignment',
                'assignment__course',
                'student',
            ).get(id=submission_id)
        except Submission.DoesNotExist:
            return Response(
                {'detail': 'Сдача не найдена.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        course = submission.assignment.course
        if course.teacher_id != request.user.id and request.user.role != User.Role.ADMIN:
            return Response(
                {'detail': 'У вас нет доступа к этой сдаче.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            score = Decimal(str(request.data.get('score')))
        except (TypeError, ValueError, ArithmeticError):
            return Response(
                {'detail': 'Балл должен быть числом.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not score.is_finite() or score < 0:
            return Response(
                {'detail': 'Балл не может быть отрицательным.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if score > Decimal(str(submission.assignment.max_score)):
            return Response(
                {'detail': f'Балл не может превышать {submission.assignment.max_score}.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        grade, _ = Grade.objects.update_or_create(
            submission=submission,
            defaults={
                'score': score,
                'feedback': str(request.data.get('feedback') or '').strip(),
                'graded_by': request.user,
            },
        )
        submission.status = Submission.Status.GRADED
        submission.save(update_fields=('status',))
        create_notification(
            submission.student,
            Notification.Event.SUBMISSION_GRADED,
            'Работа проверена',
            f'Ваша работа «{submission.assignment.title}» оценена: {score} из {submission.assignment.max_score}.',
            f'/courses/{submission.assignment.course_id}',
        )
        submission = Submission.objects.select_related('grade', 'student', 'assignment').get(id=submission.id)
        return Response(submission_payload(submission, request))


class StudentCourseProgressView(APIView):
    permission_classes = (IsStudent,)

    def get(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {'detail': 'Курс не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not course.enrollments.filter(
            student=request.user,
            status=Enrollment.Status.ACTIVE,
        ).exists():
            return Response(
                {'detail': 'Вы не записаны на этот курс.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson_total = course.lessons.count()
        lesson_completed = LessonProgress.objects.filter(
            lesson__course=course,
            student=request.user,
        ).count()
        lesson_percent = round(lesson_completed * 100 / lesson_total, 1) if lesson_total else 100.0

        submissions = Submission.objects.filter(
            assignment__course=course,
            student=request.user,
        ).select_related('grade', 'assignment').order_by('-submitted_at')
        assignment_total = course.assignments.count()
        graded_submissions = []
        for submission in submissions:
            try:
                submission.grade
                graded_submissions.append(submission)
            except Grade.DoesNotExist:
                pass
        assignments_percent = (
            round(len(graded_submissions) * 100 / assignment_total, 1)
            if assignment_total else 100.0
        )
        course_percent = round((lesson_percent + assignments_percent) / 2, 1)

        earned = Decimal('0')
        max_score = Decimal('0')
        history = []
        for submission in submissions:
            assignment_max = Decimal(str(submission.assignment.max_score))
            max_score += assignment_max
            score = None
            try:
                score = Decimal(str(submission.grade.score))
                earned += score
                feedback = submission.grade.feedback
            except Grade.DoesNotExist:
                feedback = ''
            history.append({
                'submission_id': submission.id,
                'assignment_id': submission.assignment.id,
                'assignment': submission.assignment.title,
                'status': submission.status,
                'submitted_at': submission.submitted_at.isoformat(),
                'score': str(score) if score is not None else None,
                'max_score': submission.assignment.max_score,
                'feedback': feedback,
            })
        final_percent = round(float(earned * 100 / max_score), 1) if max_score else 0.0

        return Response({
            'course_id': course.id,
            'course_title': course.title,
            'lessons': {
                'completed': lesson_completed,
                'total': lesson_total,
                'percent': lesson_percent,
            },
            'assignments': {
                'graded': len(graded_submissions),
                'total': assignment_total,
                'percent': assignments_percent,
            },
            'course_percent': course_percent,
            'final_score': {
                'earned': str(earned),
                'max': str(max_score),
                'percent': final_percent,
            },
            'history': history,
        })


class AdminCoursesView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        delete_expired_courses()
        courses = Course.objects.select_related('teacher')
        return Response([{
            'id': course.id,
            'title': course.title,
            'description': course.description,
            'is_blocked': course.is_blocked,
            'created_at': course.created_at.isoformat(),
            'start_date': course.start_date.isoformat() if course.start_date else None,
            'end_date': course.end_date.isoformat() if course.end_date else None,
            'teacher': {
                'id': course.teacher.id,
                'username': course.teacher.username,
            },
            'enrollment_count': course.enrollments.count(),
        } for course in courses])


class AdminCourseDetailView(APIView):
    permission_classes = (IsAdmin,)

    def patch(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response({'detail': 'Course not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'is_blocked' in request.data:
            course.is_blocked = bool(request.data['is_blocked'])
        if 'title' in request.data:
            course.title = str(request.data['title']).strip()
        if 'description' in request.data:
            course.description = str(request.data['description'])

        course.save()
        return Response({
            'id': course.id,
            'title': course.title,
            'description': course.description,
            'is_blocked': course.is_blocked,
        })

    def delete(self, request, course_id):
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response({'detail': 'Курс не найден.'}, status=status.HTTP_404_NOT_FOUND)
        course_title = course.title
        course.delete()
        return Response({'detail': f'Курс «{course_title}» удалён.'})


class AdminGradesView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        grades = Grade.objects.select_related(
            'submission',
            'submission__student',
            'submission__assignment',
            'graded_by',
        )
        return Response([grade_payload(grade) for grade in grades])


class AdminGradeDetailView(APIView):
    permission_classes = (IsAdmin,)

    def patch(self, request, grade_id):
        try:
            grade = Grade.objects.select_related(
                'submission',
                'submission__student',
                'submission__assignment',
            ).get(id=grade_id)
        except Grade.DoesNotExist:
            return Response({'detail': 'Grade not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'score' in request.data:
            try:
                score = float(request.data['score'])
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Invalid score.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if score < 0:
                return Response(
                    {'detail': 'Score cannot be negative.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            grade.score = score
        if 'feedback' in request.data:
            grade.feedback = str(request.data['feedback'])
        grade.graded_by = request.user
        grade.save()
        submission = grade.submission
        create_notification(
            submission.student,
            Notification.Event.SUBMISSION_GRADED,
            'Работа проверена',
            f'Ваша работа «{submission.assignment.title}» оценена: {grade.score} из {submission.assignment.max_score}.',
            f'/courses/{submission.assignment.course_id}',
        )
        return Response(grade_payload(grade))


def grade_payload(grade):
    submission = grade.submission
    return {
        'id': grade.id,
        'score': str(grade.score),
        'feedback': grade.feedback,
        'graded_at': grade.graded_at.isoformat(),
        'student': {
            'id': submission.student.id,
            'username': submission.student.username,
        },
        'assignment': {
            'id': submission.assignment.id,
            'title': submission.assignment.title,
        },
    }


def health_check(request):
    return JsonResponse({'status': 'ok'})
