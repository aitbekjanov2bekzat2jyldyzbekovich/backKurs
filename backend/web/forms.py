from django import forms
from django.contrib.auth.forms import UserCreationForm
from api.models import *


class Register(UserCreationForm):
    class Meta:
        model = User
        fields = ('username',)


def model_form(model_, fields_):
    widgets = {}
    for name in fields_:
        if name.endswith('date') and name != 'due_date':
            widgets[name] = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
        elif name.endswith('_time'):
            widgets[name] = forms.TimeInput(attrs={'type': 'time'})
        elif name == 'due_date':
            widgets[name] = forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')
    return forms.modelform_factory(model_, fields=fields_, widgets=widgets)


class QuestionForm(forms.ModelForm):
    options = forms.CharField(label='Варианты (по одному в строке)', widget=forms.Textarea, required=False)
    correct = forms.CharField(label='Правильный ответ (несколько — по строкам)', widget=forms.Textarea)

    class Meta:
        model = Question
        fields = ('text', 'question_type', 'points', 'order')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        value = self.instance.correct_answer
        self.initial['options'] = '\n'.join(map(str, self.instance.choices or []))
        self.initial['correct'] = '\n'.join(map(str, value)) if isinstance(value, list) else value

    def save(self, commit=True):
        lines = lambda key: [s.strip() for s in self.cleaned_data[key].splitlines() if s.strip()]
        self.instance.choices = lines('options')
        correct = lines('correct')
        self.instance.correct_answer = correct if self.instance.question_type == 'multiple' else ' '.join(correct)
        return super().save(commit)


FORMS = {
    'course': model_form(Course, ['title', 'description', 'cover', 'start_date', 'end_date', 'format', 'address']),
    'lesson': model_form(Lesson, ['title', 'content', 'pdf', 'order']),
    'plan': model_form(CoursePlan, ['title', 'description', 'start_date', 'end_date', 'order']),
    'schedule': model_form(Schedule, ['title', 'lesson', 'date', 'start_time', 'end_time', 'location', 'online_link']),
    'assignment': model_form(Assignment, ['title', 'lesson', 'description', 'is_test', 'due_date', 'max_score']),
    'invite': model_form(CourseInvite, ['expires_at', 'max_uses', 'is_active']),
    'question': QuestionForm,
}
