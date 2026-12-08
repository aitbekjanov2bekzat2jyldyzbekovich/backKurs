from django.http import JsonResponse
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Course, Grade, User
from .permissions import IsAdmin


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

        user = User.objects.create_user(
            username=username,
            password=password,
            email=(request.data.get('email') or '').strip(),
            first_name=(request.data.get('first_name') or '').strip(),
            last_name=(request.data.get('last_name') or '').strip(),
            role=User.Role.STUDENT,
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
        'role': user.role,
        'is_active': user.is_active,
    }


class AdminStatsView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        return Response({
            'users': User.objects.count(),
            'admins': User.objects.filter(role=User.Role.ADMIN).count(),
            'teachers': User.objects.filter(role=User.Role.TEACHER).count(),
            'students': User.objects.filter(role=User.Role.STUDENT).count(),
            'blocked_users': User.objects.filter(is_active=False).count(),
            'courses': Course.objects.count(),
            'blocked_courses': Course.objects.filter(is_blocked=True).count(),
            'grades': Grade.objects.count(),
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


class AdminCoursesView(APIView):
    permission_classes = (IsAdmin,)

    def get(self, request):
        courses = Course.objects.select_related('teacher')
        return Response([{
            'id': course.id,
            'title': course.title,
            'description': course.description,
            'is_blocked': course.is_blocked,
            'created_at': course.created_at.isoformat(),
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
            grade = Grade.objects.select_related('submission').get(id=grade_id)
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
