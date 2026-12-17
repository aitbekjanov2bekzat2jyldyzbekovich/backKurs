import secrets
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.static import serve
from django.conf import settings

from api.models import *
from .forms import FORMS, Register


def notify(user, event, title, message, link):
    Notification.objects.create(recipient=user, event=event, title=title, message=message, link=link)


def can_manage(user, course):
    return user.role == 'admin' or course.teacher_id == user.id


def get_course(user, pk):
    """Курс, доступный пользователю."""
    course = get_object_or_404(Course, pk=pk)
    if can_manage(user, course):
        return course
    if course.is_blocked or not course.enrollments.filter(student=user, status__in=['active', 'completed']).exists():
        raise PermissionDenied
    return course


def own_course(user, pk):
    course = get_object_or_404(Course, pk=pk)
    if not can_manage(user, course) or (course.is_blocked and user.role != 'admin'):
        raise PermissionDenied
    return course


def register(request):
    form = Register(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        return redirect('home')
    return render(request, 'web/form.html', {'form': form, 'title': 'Регистрация'})


@login_required
def home(request):
    user = request.user
    if user.role == 'student':
        courses = Course.objects.filter(enrollments__student=user, is_blocked=False,
                                        enrollments__status__in=['active', 'completed'])
    else:
        courses = Course.objects.all() if user.role == 'admin' else user.courses.all()
    return render(request, 'web/home.html', {'courses': courses.order_by('-created_at')})


@login_required
def course_page(request, pk):
    course = get_course(request.user, pk)
    done = set(request.user.lesson_progress.filter(lesson__course=course).values_list('lesson_id', flat=True))
    total = course.lessons.count()
    return render(request, 'web/course.html', {
        'course': course, 'manage': can_manage(request.user, course), 'done': done,
        'percent': round(len(done) * 100 / total) if total else 0,
        'lessons': course.lessons.order_by('order'),
        'plans': course.plans.order_by('order'),
        'schedule': course.schedule.order_by('date', 'start_time'),
    })


@login_required
def edit(request, kind, course_id=None, pk=None, parent=None):
    """Создание и изменение всех объектов курса."""
    if kind not in FORMS:
        raise Http404
    form_class = FORMS[kind]
    model = form_class._meta.model
    if kind == 'course':
        if request.user.role not in ('teacher', 'admin'):
            raise PermissionDenied
        course = own_course(request.user, pk) if pk else None
        obj = course or Course(teacher=request.user)
    else:
        course = own_course(request.user, course_id)
        if kind == 'question':
            assignment = get_object_or_404(course.assignments, pk=parent)
            obj = get_object_or_404(assignment.questions, pk=pk) if pk else Question(assignment=assignment)
        else:
            obj = get_object_or_404(model, pk=pk, course=course) if pk else model(course=course)
        if kind == 'invite' and not pk:
            obj.created_by, obj.code = request.user, secrets.token_urlsafe(8)

    if request.method == 'POST' and 'delete' in request.POST and pk:
        obj.delete()
        return redirect('course', course.pk) if kind != 'course' else redirect('home')

    form = form_class(request.POST or None, request.FILES or None, instance=obj)
    for name in ('lesson',):
        if name in form.fields:
            form.fields[name].queryset = course.lessons.all()
    if form.is_valid():
        try:
            obj.validate_constraints()
            obj = form.save()
        except ValidationError:
            form.add_error(None, 'Такой порядковый номер уже занят.')
        else:
            if kind == 'lesson':
                for e in obj.course.enrollments.filter(status='active'):
                    notify(e.student, 'lesson_updated', 'Урок обновлён', obj.title, f'/courses/{obj.course_id}/')
            return redirect('course', obj.pk if kind == 'course' else course.pk)
    return render(request, 'web/form.html', {'form': form, 'title': model._meta.verbose_name, 'can_delete': pk})


@login_required
def join(request, code=None):
    code = code or request.POST.get('code', '').strip()
    invite = CourseInvite.objects.select_related('course').filter(code=code).first()
    error = None
    if request.user.role == 'teacher':
        error = 'Присоединиться к курсу может ученик.'
    elif not invite or not invite.is_active or invite.course.is_blocked:
        error = 'Приглашение не найдено или отключено.'
    elif invite.expires_at and invite.expires_at < timezone.now():
        error = 'Срок приглашения истёк.'
    elif invite.max_uses is not None and invite.uses >= invite.max_uses:
        error = 'Лимит приглашения исчерпан.'
    if not error and request.method == 'POST':
        with transaction.atomic():
            invite = CourseInvite.objects.select_for_update().get(pk=invite.pk)
            if invite.max_uses is None or invite.uses < invite.max_uses:
                _, created = Enrollment.objects.get_or_create(course=invite.course, student=request.user)
                if created:
                    invite.uses += 1
                    invite.save(update_fields=['uses'])
                    notify(invite.course.teacher, 'course_enrolled', 'Новый ученик на курсе',
                           request.user.username, f'/courses/{invite.course_id}/')
        return redirect('course', invite.course_id)
    return render(request, 'web/join.html', {'invite': invite, 'error': error})


@login_required
@require_POST
def complete(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    get_course(request.user, lesson.course_id)
    LessonProgress.objects.get_or_create(lesson=lesson, student=request.user)
    return redirect('course', lesson.course_id)


def is_correct(question, value):
    correct = question.correct_answer
    if question.question_type == 'multiple':
        return set(value) == set(map(str, correct if isinstance(correct, list) else [correct]))
    answer = value[0] if value else ''
    if question.question_type == 'text':
        return answer.strip().lower() == str(correct or '').strip().lower()
    return answer == str(correct or '')


@login_required
def assignment_page(request, pk):
    item = get_object_or_404(Assignment.objects.select_related('course'), pk=pk)
    course = get_course(request.user, item.course_id)
    manage = can_manage(request.user, course)
    submission = item.submissions.filter(student=request.user).first()
    closed = bool(item.due_date and item.due_date < timezone.now())
    locked = closed or bool(submission and submission.status == 'graded')
    questions = item.questions.order_by('order', 'id')

    if request.method == 'POST' and not manage:
        if locked or not course.enrollments.filter(student=request.user, status='active').exists():
            raise PermissionDenied
        given = {q.id: request.POST.getlist(f'q{q.id}') for q in questions}
        answers = {str(q.id): given[q.id] if q.question_type == 'multiple' else ''.join(given[q.id])
                   for q in questions}
        text, upload = request.POST.get('answer', '').strip(), request.FILES.get('file')
        if not (text or upload or any(answers.values())):
            messages.error(request, 'Добавьте ответ или файл.')
            return redirect('assignment', pk)
        submission = submission or Submission(assignment=item, student=request.user)
        submission.answer, submission.answers = text, answers
        submission.status, submission.submitted_at = 'submitted', timezone.now()
        if upload:
            submission.file = upload
        submission.save()
        notify(course.teacher, 'submission_submitted', 'Получена новая работа',
               f'{request.user.username}: {item.title}', f'/assignments/{item.pk}/')
        if item.is_test:
            score = sum(q.points for q in questions if is_correct(q, given[q.id]))
            Grade.objects.update_or_create(submission=submission,
                                           defaults={'score': min(score, item.max_score)})
            submission.status = 'graded'
            submission.save(update_fields=['status'])
        return redirect('assignment', pk)

    return render(request, 'web/assignment.html', {
        'item': item, 'course': course, 'manage': manage, 'locked': locked, 'questions': questions,
        'submission': submission,
        'submissions': item.submissions.select_related('student', 'grade') if manage else None,
    })


@login_required
@require_POST
def grade(request, pk):
    submission = get_object_or_404(Submission.objects.select_related('assignment'), pk=pk)
    own_course(request.user, submission.assignment.course_id)
    try:
        score = Decimal(request.POST.get('score', ''))
        if not 0 <= score <= submission.assignment.max_score:
            raise ValueError
    except (ArithmeticError, ValueError):
        messages.error(request, 'Некорректный балл.')
    else:
        Grade.objects.update_or_create(submission=submission, defaults={
            'score': score, 'feedback': request.POST.get('feedback', ''), 'graded_by': request.user})
        submission.status = 'graded'
        submission.save(update_fields=['status'])
        notify(submission.student, 'submission_graded', 'Работа проверена',
               submission.assignment.title, f'/assignments/{submission.assignment_id}/')
    return redirect('assignment', submission.assignment_id)


@login_required
def notifications(request):
    items = list(request.user.notifications.order_by('-created_at')[:50])
    request.user.notifications.update(is_read=True)
    return render(request, 'web/notifications.html', {'items': items})


@login_required
def media(request, path):
    user = request.user
    if '..' in path:
        raise Http404
    if path.startswith('lesson_pdfs/'):
        get_course(user, get_object_or_404(Lesson, pdf=path).course_id)
    elif path.startswith('submission_files/'):
        s = get_object_or_404(Submission, file=path)
        if s.student_id != user.id and not can_manage(user, s.assignment.course):
            raise PermissionDenied
    return serve(request, path, document_root=settings.MEDIA_ROOT)
