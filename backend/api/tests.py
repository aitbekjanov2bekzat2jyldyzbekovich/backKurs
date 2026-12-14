from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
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
    LessonProgress,
    Notification,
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
    def test_registration_without_invite_is_forbidden(self):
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

        self.assertEqual(response.status_code, 403)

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
        self.assertTrue(
            Notification.objects.filter(
                recipient=user,
                event=Notification.Event.LOGIN,
            ).exists()
        )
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


class CourseInviteTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='invite-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.course = Course.objects.create(
            title='Invitation course',
            teacher=self.teacher,
        )

    def test_registration_via_invite_creates_enrollment(self):
        invite = CourseInvite.objects.create(
            course=self.course,
            code='REG-INVITE',
            created_by=self.teacher,
        )
        response = self.client.post(
            '/api/auth/register/',
            {
                'username': 'invited-student',
                'password': 'StrongPassword123',
                'password_confirm': 'StrongPassword123',
                'invite_code': invite.code,
            },
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        student = User.objects.get(username='invited-student')
        self.assertTrue(
            Enrollment.objects.filter(course=self.course, student=student).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher,
                event=Notification.Event.COURSE_ENROLLED,
            ).exists()
        )
        invite.refresh_from_db()
        self.assertEqual(invite.uses, 1)

    def test_user_can_only_read_and_mark_own_notifications(self):
        own_notification = Notification.objects.create(
            recipient=self.teacher,
            event=Notification.Event.LOGIN,
            title='Вход выполнен',
            message='Вы вошли.',
        )
        other_user = User.objects.create_user(
            username='another-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        other_notification = Notification.objects.create(
            recipient=other_user,
            event=Notification.Event.LOGIN,
            title='Вход выполнен',
            message='Вы вошли.',
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}

        response = self.client.get('/api/notifications/', **headers)
        self.assertEqual(response.status_code, 200)
        notification_ids = [item['id'] for item in response.json()['notifications']]
        self.assertIn(own_notification.id, notification_ids)
        self.assertNotIn(other_notification.id, notification_ids)

        foreign_read = self.client.patch(
            f'/api/notifications/{other_notification.id}/read/',
            **headers,
        )
        self.assertEqual(foreign_read.status_code, 404)
        own_read = self.client.patch(
            f'/api/notifications/{own_notification.id}/read/',
            **headers,
        )
        self.assertEqual(own_read.status_code, 200)
        own_notification.refresh_from_db()
        self.assertTrue(own_notification.is_read)

    def test_user_can_clear_only_own_notifications(self):
        own_notification = Notification.objects.create(
            recipient=self.teacher,
            event=Notification.Event.LOGIN,
            title='Вход выполнен',
            message='Вы вошли.',
        )
        other_user = User.objects.create_user(
            username='another-notification-user',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        other_notification = Notification.objects.create(
            recipient=other_user,
            event=Notification.Event.LOGIN,
            title='Вход выполнен',
            message='Вы вошли.',
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}

        response = self.client.delete('/api/notifications/clear/', **headers)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Notification.objects.filter(id=own_notification.id).exists()
        )
        self.assertTrue(
            Notification.objects.filter(id=other_notification.id).exists()
        )

    def test_invite_expiry_and_max_uses_are_enforced(self):
        expired = CourseInvite.objects.create(
            course=self.course,
            code='EXPIRED',
            created_by=self.teacher,
            expires_at=timezone.now() - timedelta(days=1),
        )
        response = self.client.get(f'/api/invites/{expired.code}/')
        self.assertEqual(response.status_code, 410)

        limited = CourseInvite.objects.create(
            course=self.course,
            code='LIMITED',
            created_by=self.teacher,
            max_uses=1,
            uses=1,
        )
        response = self.client.get(f'/api/invites/{limited.code}/')
        self.assertEqual(response.status_code, 410)

    def test_existing_student_cannot_join_twice_and_uses_increment_once(self):
        student = User.objects.create_user(
            username='existing-student',
            password='StrongPassword123',
            role=User.Role.STUDENT,
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': student.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}
        invite = CourseInvite.objects.create(
            course=self.course,
            code='JOIN-TWICE',
            created_by=self.teacher,
        )

        first = self.client.post(
            f'/api/invites/{invite.code}/join/',
            **headers,
        )
        second = self.client.post(
            f'/api/invites/{invite.code}/join/',
            **headers,
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        invite.refresh_from_db()
        self.assertEqual(invite.uses, 1)
        self.assertEqual(
            Enrollment.objects.filter(course=self.course, student=student).count(),
            1,
        )


class GradeProgressTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='grade-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username='grade-student',
            password='StrongPassword123',
            role=User.Role.STUDENT,
        )
        self.course = Course.objects.create(title='Progress course', teacher=self.teacher)
        Enrollment.objects.create(course=self.course, student=self.student)
        self.assignment = Assignment.objects.create(
            course=self.course,
            title='Checked task',
            max_score=100,
        )
        self.submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.student,
            answer='My answer',
        )

    def login(self, user):
        response = self.client.post(
            '/api/auth/login/',
            {'username': user.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        return {'HTTP_AUTHORIZATION': f"Bearer {response.json()['access']}"}

    def test_teacher_can_edit_grade_and_student_can_view_progress(self):
        teacher_headers = self.login(self.teacher)
        graded = self.client.patch(
            f'/api/teacher/submissions/{self.submission.id}/grade/',
            {'score': '85', 'feedback': 'Хорошая работа'},
            content_type='application/json',
            **teacher_headers,
        )
        self.assertEqual(graded.status_code, 200)
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, Submission.Status.GRADED)
        self.assertEqual(str(self.submission.grade.score), '85.00')
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                event=Notification.Event.SUBMISSION_GRADED,
                message__contains='85',
            ).exists()
        )

        student_headers = self.login(self.student)
        resubmission = self.client.post(
            f'/api/courses/{self.course.id}/assignments/{self.assignment.id}/submit/',
            {'answer': 'Изменённый ответ'},
            content_type='application/json',
            **student_headers,
        )
        self.assertEqual(resubmission.status_code, 409)
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.answer, 'My answer')

        progress = self.client.get(
            f'/api/courses/{self.course.id}/progress/',
            **student_headers,
        )
        self.assertEqual(progress.status_code, 200)
        data = progress.json()
        self.assertEqual(data['assignments']['graded'], 1)
        self.assertEqual(data['final_score']['percent'], 85.0)
        self.assertEqual(data['history'][0]['feedback'], 'Хорошая работа')


class StudentSubmissionTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='submission-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username='submission-student',
            password='StrongPassword123',
            role=User.Role.STUDENT,
        )
        self.course = Course.objects.create(title='Submission course', teacher=self.teacher)
        Enrollment.objects.create(course=self.course, student=self.student)
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.student.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}

    def test_student_can_submit_file_and_answer(self):
        assignment = Assignment.objects.create(
            course=self.course,
            title='Final assignment',
            max_score=100,
        )
        uploaded = SimpleUploadedFile('answer.txt', b'My answer', content_type='text/plain')
        response = self.client.post(
            f'/api/courses/{self.course.id}/assignments/{assignment.id}/submit/',
            {'answer': 'Готово', 'file': uploaded},
            **self.headers,
        )
        self.assertEqual(response.status_code, 200)
        submission = Submission.objects.get(assignment=assignment, student=self.student)
        self.assertEqual(submission.status, Submission.Status.SUBMITTED)
        self.assertTrue(submission.file)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher,
                event=Notification.Event.SUBMISSION_SUBMITTED,
            ).exists()
        )

    def test_test_submission_is_graded(self):
        assignment = Assignment.objects.create(
            course=self.course,
            title='Quiz',
            is_test=True,
            max_score=10,
        )
        question = Question.objects.create(
            assignment=assignment,
            text='2 + 2',
            question_type=Question.QuestionType.SINGLE,
            choices=['3', '4'],
            correct_answer='4',
            points=10,
        )
        response = self.client.post(
            f'/api/courses/{self.course.id}/assignments/{assignment.id}/submit/',
            {
                'answers': '{"%d": "4"}' % question.id,
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(response.status_code, 200)
        submission = Submission.objects.get(assignment=assignment, student=self.student)
        self.assertEqual(submission.status, Submission.Status.GRADED)
        self.assertEqual(str(submission.grade.score), '10.00')
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                event=Notification.Event.SUBMISSION_GRADED,
            ).exists()
        )


class AssignmentTestTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='assignment-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.course = Course.objects.create(title='Assignment course', teacher=self.teacher)
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}

    def test_teacher_can_create_assignment_and_questions(self):
        assignment = self.client.post(
            f'/api/teacher/courses/{self.course.id}/assignments/',
            {
                'title': 'Итоговый тест',
                'description': 'Проверочная работа',
                'is_test': True,
                'due_date': '2026-12-20T12:00:00Z',
                'max_score': 100,
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(assignment.status_code, 201)
        assignment_id = assignment.json()['id']

        question = self.client.post(
            f'/api/teacher/courses/{self.course.id}/assignments/{assignment_id}/questions/',
            {
                'text': 'Сколько будет 2 + 2?',
                'question_type': 'single',
                'choices': ['3', '4', '5'],
                'correct_answer': '4',
                'points': 10,
                'order': 1,
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(question.status_code, 201)
        self.assertTrue(question.json()['questions'][0]['correct_answer'] == '4')

        deleted = self.client.delete(
            f'/api/teacher/courses/{self.course.id}/assignments/{assignment_id}/',
            **self.headers,
        )
        self.assertEqual(deleted.status_code, 204)


class CoursePlanScheduleTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='plan-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username='plan-student',
            password='StrongPassword123',
            role=User.Role.STUDENT,
        )
        self.course = Course.objects.create(title='Plan course', teacher=self.teacher)
        Enrollment.objects.create(course=self.course, student=self.student)
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.teacher_headers = {'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}"}

    def test_teacher_can_create_plan_and_schedule(self):
        plan = self.client.post(
            f'/api/teacher/courses/{self.course.id}/plans/',
            {
                'title': 'Модуль 1',
                'description': 'Основы',
                'start_date': '2026-12-10',
                'end_date': '2026-12-12',
                'order': 1,
            },
            content_type='application/json',
            **self.teacher_headers,
        )
        self.assertEqual(plan.status_code, 201)

        schedule = self.client.post(
            f'/api/teacher/courses/{self.course.id}/schedule/',
            {
                'title': 'Первая встреча',
                'date': '2026-12-10',
                'start_time': '10:00',
                'end_time': '11:30',
                'location': 'Бишкек',
                'online_link': 'https://example.com/meeting',
            },
            content_type='application/json',
            **self.teacher_headers,
        )
        self.assertEqual(schedule.status_code, 201)
        self.assertEqual(schedule.json()['online_link'], 'https://example.com/meeting')

    def test_student_can_view_schedule(self):
        Schedule.objects.create(
            course=self.course,
            title='Student schedule',
            date=timezone.localdate(),
            start_time='10:00',
            end_time='11:00',
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.student.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        response = self.client.get(
            f'/api/courses/{self.course.id}/schedule/',
            HTTP_AUTHORIZATION=f"Bearer {login.json()['access']}",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]['title'], 'Student schedule')


class LessonTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='lesson-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username='lesson-student',
            password='StrongPassword123',
            role=User.Role.STUDENT,
        )
        self.course = Course.objects.create(title='Lesson course', teacher=self.teacher)
        Enrollment.objects.create(course=self.course, student=self.student)
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.teacher_headers = {
            'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}",
        }
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.student.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.student_headers = {
            'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}",
        }

    def test_teacher_crud_lesson_and_pdf_validation(self):
        pdf = SimpleUploadedFile('material.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        created = self.client.post(
            f'/api/teacher/courses/{self.course.id}/lessons/',
            {'title': 'First lesson', 'content': 'Material', 'order': 1, 'pdf': pdf},
            **self.teacher_headers,
        )
        self.assertEqual(created.status_code, 201)
        lesson_id = created.json()['id']
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                event=Notification.Event.LESSON_UPDATED,
                title='Добавлен новый урок',
            ).exists()
        )

        edited = self.client.patch(
            f'/api/teacher/lessons/{lesson_id}/',
            {'title': 'Updated lesson', 'order': 2},
            content_type='application/json',
            **self.teacher_headers,
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student,
                event=Notification.Event.LESSON_UPDATED,
            ).count(),
            2,
        )
        self.client.patch(
            f'/api/teacher/lessons/{lesson_id}/',
            {'title': 'Updated lesson'},
            content_type='application/json',
            **self.teacher_headers,
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student,
                event=Notification.Event.LESSON_UPDATED,
            ).count(),
            2,
        )

        deleted = self.client.delete(
            f'/api/teacher/lessons/{lesson_id}/',
            **self.teacher_headers,
        )
        self.assertEqual(deleted.status_code, 204)

    def test_student_can_view_and_complete_lesson_once(self):
        lesson = Lesson.objects.create(
            course=self.course,
            title='Student lesson',
            order=1,
        )
        listed = self.client.get(
            f'/api/courses/{self.course.id}/lessons/',
            **self.student_headers,
        )
        self.assertEqual(listed.status_code, 200)
        self.assertFalse(listed.json()[0]['completed'])

        completed = self.client.post(
            f'/api/lessons/{lesson.id}/complete/',
            **self.student_headers,
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(
            LessonProgress.objects.filter(lesson=lesson, student=self.student).count(),
            1,
        )


class TeacherCourseTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='course-owner',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        login = self.client.post(
            '/api/auth/login/',
            {'username': self.teacher.username, 'password': 'StrongPassword123'},
            content_type='application/json',
        )
        self.headers = {
            'HTTP_AUTHORIZATION': f"Bearer {login.json()['access']}",
        }

    def test_teacher_can_create_edit_and_delete_course(self):
        created = self.client.post(
            '/api/teacher/courses/',
            {
                'title': 'Django basics',
                'description': 'Backend development',
                'start_date': '2026-12-10',
                'end_date': '2026-12-20',
                'format': 'offline',
                'address': 'Бишкек, ул. Ленина 1',
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(created.status_code, 201)
        course_id = created.json()['id']

        edited = self.client.patch(
            f'/api/teacher/courses/{course_id}/',
            {
                'title': 'Django advanced',
                'format': 'online',
                'address': '',
            },
            content_type='application/json',
            **self.headers,
        )
        self.assertEqual(edited.status_code, 200)
        course = Course.objects.get(id=course_id)
        self.assertEqual(course.title, 'Django advanced')
        self.assertEqual(course.format, Course.Format.ONLINE)
        self.assertEqual(course.address, '')

        deleted = self.client.delete(
            f'/api/teacher/courses/{course_id}/',
            **self.headers,
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Course.objects.filter(id=course_id).exists())

    def test_teacher_cannot_manage_another_teachers_course(self):
        other = User.objects.create_user(
            username='other-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        course = Course.objects.create(title='Other course', teacher=other)

        response = self.client.patch(
            f'/api/teacher/courses/{course.id}/',
            {'title': 'Changed'},
            content_type='application/json',
            **self.headers,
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

    def test_superuser_without_app_role_logs_in_as_admin(self):
        superuser = User.objects.create_superuser(
            username='system-admin',
            email='system-admin@example.com',
            password='StrongPassword123',
        )

        login = self.client.post(
            '/api/auth/login/',
            {'username': 'system-admin', 'password': 'StrongPassword123'},
            content_type='application/json',
        )

        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()['user']['role'], 'admin')
        superuser.refresh_from_db()
        self.assertEqual(superuser.role, User.Role.ADMIN)

        access = login.json()['access']
        response = self.client.get(
            '/api/admin/stats/',
            HTTP_AUTHORIZATION=f'Bearer {access}',
        )
        self.assertEqual(response.status_code, 200)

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

    def test_expired_courses_are_deleted_automatically(self):
        teacher = User.objects.create_user(
            username='expiry-teacher',
            password='StrongPassword123',
            role=User.Role.TEACHER,
        )
        expired = Course.objects.create(
            title='Expired course',
            teacher=teacher,
            end_date=timezone.localdate() - timedelta(days=1),
        )
        active = Course.objects.create(
            title='Active course',
            teacher=teacher,
            end_date=timezone.localdate() + timedelta(days=1),
        )

        response = self.client.get('/api/admin/stats/', **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Course.objects.filter(id=expired.id).exists())
        self.assertTrue(Course.objects.filter(id=active.id).exists())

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
