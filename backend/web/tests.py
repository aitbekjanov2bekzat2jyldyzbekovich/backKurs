from django.test import TestCase, override_settings
from api.models import *


@override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class FlowTest(TestCase):
    def test_teacher_and_student(self):
        teacher = User.objects.create_user('t', password='x', role='teacher')
        student = User.objects.create_user('s', password='x')
        self.client.force_login(teacher)
        self.client.post('/new-course/', {'title': 'C', 'format': 'online'})
        c = Course.objects.get()
        add = f'/courses/{c.pk}/add/'
        self.client.post(add + 'lesson/', {'title': 'L', 'order': 1})
        self.client.post(add + 'invite/', {'is_active': 'on'})
        self.client.post(add + 'assignment/', {'title': 'A', 'is_test': 'on', 'max_score': 10})
        a = Assignment.objects.get()
        self.client.post(f'/courses/{c.pk}/assignments/{a.pk}/question/',
                         {'text': 'Q', 'question_type': 'single', 'points': 5, 'order': 1,
                          'options': '1\n2', 'correct': '2'})
        for url in ('/', f'/courses/{c.pk}/', f'/assignments/{a.pk}/', add + 'schedule/', add + 'plan/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        self.client.force_login(student)
        self.assertEqual(self.client.get(f'/courses/{c.pk}/').status_code, 403)
        self.client.post(f'/join/{CourseInvite.objects.get().code}/')
        self.client.post(f'/lessons/{Lesson.objects.get().pk}/done/')
        self.client.post(f'/assignments/{a.pk}/', {f'q{a.questions.get().pk}': '2'})
        self.assertEqual(Grade.objects.get().score, 5)
        self.assertEqual(self.client.get(add + 'lesson/').status_code, 403)
        for url in (f'/courses/{c.pk}/', f'/assignments/{a.pk}/', '/notifications/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
