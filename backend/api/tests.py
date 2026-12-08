from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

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


class DatabaseModelsTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='teacher',
            password='test-password',
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username='student',
            password='test-password',
            role=User.Role.STUDENT,
        )
        self.course = Course.objects.create(
            title='Python',
            description='Backend course',
            teacher=self.teacher,
        )

    def test_course_models_can_be_linked(self):
        enrollment = Enrollment.objects.create(
            course=self.course,
            student=self.student,
        )
        invite = CourseInvite.objects.create(
            course=self.course,
            code='PYTHON-2026',
            created_by=self.teacher,
        )
        lesson = Lesson.objects.create(
            course=self.course,
            title='Django models',
            content='Database basics',
            order=1,
        )
        plan = CoursePlan.objects.create(
            course=self.course,
            title='Module 1',
            order=1,
        )
        schedule = Schedule.objects.create(
            course=self.course,
            lesson=lesson,
            title='Django lesson',
            date=timezone.localdate(),
            start_time='10:00',
            end_time='11:30',
        )
        assignment = Assignment.objects.create(
            course=self.course,
            lesson=lesson,
            title='Create models',
            due_date=timezone.now(),
        )
        question = Question.objects.create(
            assignment=assignment,
            text='What is a model?',
            choices=['A database table', 'A URL'],
            correct_answer='A database table',
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answers={'0': 'A database table'},
        )
        grade = Grade.objects.create(
            submission=submission,
            score='95',
            feedback='Good work',
            graded_by=self.teacher,
        )

        self.assertEqual(enrollment.course, self.course)
        self.assertEqual(invite.course, self.course)
        self.assertEqual(plan.course, self.course)
        self.assertEqual(schedule.lesson, lesson)
        self.assertEqual(question.assignment, assignment)
        self.assertEqual(submission.student, self.student)
        self.assertEqual(grade.submission, submission)

    def test_duplicate_enrollment_is_rejected(self):
        Enrollment.objects.create(course=self.course, student=self.student)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Enrollment.objects.create(course=self.course, student=self.student)

    def test_duplicate_submission_is_rejected(self):
        assignment = Assignment.objects.create(
            course=self.course,
            title='Quiz',
        )
        Submission.objects.create(assignment=assignment, student=self.student)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Submission.objects.create(assignment=assignment, student=self.student)


class AuthenticationTests(TestCase):
    def test_registration_returns_jwt_tokens(self):
        response = self.client.post(
            '/api/auth/register/',
            {
        'username': 'newstudent',
        'password': 'StrongPassword123',
        'password_confirm': 'StrongPassword123',
        'role': 'student',
            },
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertIn('access', response.json())
        self.assertIn('refresh', response.json())
        self.assertEqual(response.json()['user']['role'], User.Role.STUDENT)

    def test_login_and_protected_me_endpoint(self):
        user = User.objects.create_user(
            username='login-user',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': user.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )

        self.assertEqual(login.status_code, 200)
        access = login.json()['access']
        me = self.client.get(
            '/api/auth/me/',
            HTTP_AUTHORIZATION=f'Bearer {access}',
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['user']['username'], user.username)

    def test_blocked_user_cannot_login(self):
        user = User.objects.create_user(
            username='blocked-user',
            password='StrongPassword123',
            is_active=False,
        )
        response = self.client.post(
            '/api/auth/login/',
            {'username': user.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 403)


class AdminPanelTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='StrongPassword123',
            role=User.Role.ADMIN,
        )
        self.login = self.client.post(
            '/api/auth/login/',
            {'username': 'admin', 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.access = self.login.json()['access']
        self.headers = {'HTTP_AUTHORIZATION': f'Bearer {self.access}'}

    def test_admin_stats_and_create_teacher(self):
        stats = self.client.get('/api/admin/stats/', **self.headers)
        self.assertEqual(stats.status_code, 200)

        created = self.client.post(
            '/api/admin/users/',
            {
                'username': 'new-teacher',
                'password': 'StrongPassword123',
                'role': 'teacher',
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(created.status_code, 201)
        teacher = User.objects.get(username='new-teacher')
        self.assertEqual(teacher.role, User.Role.TEACHER)

    def test_admin_can_block_role_and_delete_user(self):
        user = User.objects.create_user(
            username='managed-user',
            password='StrongPassword123',
        )
        changed = self.client.patch(
            f'/api/admin/users/{user.id}/',
            {'role': 'teacher', 'is_active': False},
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(changed.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.TEACHER)
        self.assertFalse(user.is_active)

        deleted = self.client.delete(
            f'/api/admin/users/{user.id}/',
            **self.headers,
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(User.objects.filter(id=user.id).exists())

    def test_admin_can_block_course_and_edit_grade(self):
        teacher = User.objects.create_user(
            username='course-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        student = User.objects.create_user(
            username='course-student',
            password='StrongPassword123',
        )
        course = Course.objects.create(title='Course', teacher=teacher)
        assignment = Assignment.objects.create(course=course, title='Assignment')
        submission = Submission.objects.create(
            assignment=assignment,
            student=student,
        )
        grade = Grade.objects.create(submission=submission, score='50')

        blocked = self.client.patch(
            f'/api/admin/courses/{course.id}/',
            {'is_blocked': True},
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(blocked.status_code, 200)
        course.refresh_from_db()
        self.assertTrue(course.is_blocked)

        edited = self.client.patch(
            f'/api/admin/grades/{grade.id}/',
            {'score': '88', 'feedback': 'Updated by admin'},
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(edited.status_code, 200)
        grade.refresh_from_db()
        self.assertEqual(str(grade.score), '88.00')
        self.assertEqual(grade.feedback, 'Updated by admin')
