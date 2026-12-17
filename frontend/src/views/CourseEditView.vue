<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import DefaultLayout from '../layouts/DefaultLayout.vue'
import { useAlertStore } from '../stores/alert'

interface Course {
  id: number
  title: string
  description: string
  cover: string | null
  start_date: string | null
  end_date: string | null
  format: 'online' | 'offline'
  address: string
}

interface Lesson {
  id: number
  title: string
  content: string
  pdf: string | null
  order: number
}

interface ScheduleItem {
  id: number
  lesson: number | null
  title: string
  date: string
  start_time: string
  end_time: string
  location: string
  online_link: string
}

interface AssignmentQuestion {
  id: number
  text: string
  question_type: 'text' | 'single' | 'multiple'
  choices: string[]
  correct_answer: string | string[] | null
  points: number
  order: number
}

interface Assignment {
  id: number
  lesson: number | null
  title: string
  description: string
  is_test: boolean
  due_date: string | null
  max_score: number
  questions: AssignmentQuestion[]
}

const route = useRoute()
const router = useRouter()
const alerts = useAlertStore()
const courseId = computed(() => Number(route.params.id))
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const lessons = ref<Lesson[]>([])
const schedule = ref<ScheduleItem[]>([])
const scheduleSaving = ref(false)
const scheduleForm = reactive({
  title: '',
  date: '',
  start_time: '',
  end_time: '',
  location: '',
  online_link: '',
  lesson: '',
})
const lessonSaving = ref(false)
const lessonFeedback = ref<{ kind: 'success' | 'error'; message: string } | null>(null)
let lessonFeedbackTimer: number | undefined
const lessonForm = reactive({
  title: '',
  content: '',
  order: '',
  pdf: null as File | null,
})
const assignments = ref<Assignment[]>([])
const assignmentSaving = ref(false)
const editingAssignmentId = ref<number | null>(null)
const editingAssignmentIsTest = ref<boolean | null>(null)
const assignmentForm = reactive({
  title: '',
  description: '',
  due_date: '',
  max_score: '100',
  lesson: '',
})
const testForm = reactive({
  title: '',
  description: '',
  due_date: '',
  max_score: '100',
  lesson: '',
})
const questionForm = reactive({
  text: '',
  question_type: 'text' as 'text' | 'single' | 'multiple',
  choices: '',
  correct_answer: '',
  points: '1',
  order: '',
})
const form = reactive({
  title: '',
  description: '',
  start_date: '',
  end_date: '',
  format: 'online' as 'online' | 'offline',
  address: '',
  cover: null as File | null,
})

function showLessonFeedback(kind: 'success' | 'error', message: string) {
  lessonFeedback.value = { kind, message }
  if (lessonFeedbackTimer) window.clearTimeout(lessonFeedbackTimer)
  lessonFeedbackTimer = window.setTimeout(() => {
    lessonFeedback.value = null
    lessonFeedbackTimer = undefined
  }, 5000)
}

async function loadCourse() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await http.get('/teacher/courses/')
    const course = (data as Course[]).find((item) => item.id === courseId.value)
    if (!course) {
      error.value = 'Курс не найден.'
      return
    }
    form.title = course.title
    form.description = course.description
    form.start_date = course.start_date || ''
    form.end_date = course.end_date || ''
    form.format = course.format
    form.address = course.address
    const lessonsResponse = await http.get(`/teacher/courses/${courseId.value}/lessons/`)
    lessons.value = lessonsResponse.data
    const assignmentsResponse = await http.get(`/teacher/courses/${courseId.value}/assignments/`)
    assignments.value = assignmentsResponse.data
    const scheduleResponse = await http.get(`/teacher/courses/${courseId.value}/schedule/`)
    schedule.value = scheduleResponse.data
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить курс.'
  } finally {
    loading.value = false
  }
}

function onCoverChange(event: Event) {
  const input = event.target as HTMLInputElement
  form.cover = input.files?.[0] || null
}

async function saveCourse() {
  error.value = ''
  if (!form.title.trim()) {
    error.value = 'Укажите название курса.'
    return
  }
  if (form.format === 'offline' && !form.address.trim()) {
    error.value = 'Укажите адрес проведения офлайн-курса.'
    return
  }

  const payload = new FormData()
  payload.append('title', form.title)
  payload.append('description', form.description)
  payload.append('start_date', form.start_date)
  payload.append('end_date', form.end_date)
  payload.append('format', form.format)
  payload.append('address', form.format === 'offline' ? form.address : '')
  if (form.cover) payload.append('cover', form.cover)

  saving.value = true
  try {
    await http.patch(`/teacher/courses/${courseId.value}/`, payload)
    alerts.success('Курс изменён.')
    await router.push('/dashboard')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось сохранить изменения.'
    error.value = message
    alerts.error(message)
  } finally {
    saving.value = false
  }
}

const editingLessonId = ref<number | null>(null)

function onLessonPdfChange(event: Event) {
  const input = event.target as HTMLInputElement
  lessonForm.pdf = input.files?.[0] || null
}

function editLesson(lesson: Lesson) {
  editingLessonId.value = lesson.id
  lessonFeedback.value = null
  lessonForm.title = lesson.title
  lessonForm.content = lesson.content
  lessonForm.order = String(lesson.order)
  lessonForm.pdf = null
  error.value = ''
}

function resetLessonForm() {
  editingLessonId.value = null
  lessonForm.title = ''
  lessonForm.content = ''
  lessonForm.order = ''
  lessonForm.pdf = null
}

async function saveLesson() {
  lessonFeedback.value = null
  if (!lessonForm.title.trim()) {
    showLessonFeedback('error', 'Укажите название урока.')
    return
  }
  const payload = new FormData()
  payload.append('title', lessonForm.title)
  payload.append('content', lessonForm.content)
  payload.append('order', lessonForm.order || String(lessons.value.length + 1))
  if (lessonForm.pdf) payload.append('pdf', lessonForm.pdf)

  lessonSaving.value = true
  error.value = ''
  try {
    const isEditing = editingLessonId.value !== null
    if (editingLessonId.value) {
      await http.patch(`/teacher/lessons/${editingLessonId.value}/`, payload)
    } else {
      await http.post(`/teacher/courses/${courseId.value}/lessons/`, payload)
    }
    showLessonFeedback('success', isEditing ? 'Урок изменён.' : 'Урок добавлен.')
    alerts.success(isEditing ? 'Урок изменён.' : 'Урок добавлен.')
    resetLessonForm()
    try {
      const { data } = await http.get(`/teacher/courses/${courseId.value}/lessons/`)
      lessons.value = data
    } catch {
      showLessonFeedback('error', 'Урок сохранён, но список уроков не удалось обновить.')
    }
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось сохранить урок.'
    showLessonFeedback('error', message)
    alerts.error(message)
  } finally {
    lessonSaving.value = false
  }
}

async function deleteLesson(lesson: Lesson) {
  if (!window.confirm(`Удалить урок «${lesson.title}»?`)) return
  try {
    await http.delete(`/teacher/lessons/${lesson.id}/`)
    const { data } = await http.get(`/teacher/courses/${courseId.value}/lessons/`)
    lessons.value = data
    alerts.success('Урок удалён.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось удалить урок.'
    error.value = message
    alerts.error(message)
  }
}

function resetScheduleForm() {
  scheduleForm.title = ''
  scheduleForm.date = ''
  scheduleForm.start_time = ''
  scheduleForm.end_time = ''
  scheduleForm.location = ''
  scheduleForm.online_link = ''
  scheduleForm.lesson = ''
}

async function saveSchedule() {
  scheduleSaving.value = true
  error.value = ''
  try {
    await http.post(`/teacher/courses/${courseId.value}/schedule/`, scheduleForm)
    resetScheduleForm()
    const { data } = await http.get(`/teacher/courses/${courseId.value}/schedule/`)
    schedule.value = data
    alerts.success('Занятие добавлено.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось добавить занятие в расписание.'
    error.value = message
    alerts.error(message)
  } finally {
    scheduleSaving.value = false
  }
}

async function deleteSchedule(item: ScheduleItem) {
  if (!window.confirm(`Удалить занятие «${item.title}» из расписания?`)) return
  try {
    await http.delete(`/teacher/courses/${courseId.value}/schedule/${item.id}/`)
    const { data } = await http.get(`/teacher/courses/${courseId.value}/schedule/`)
    schedule.value = data
    alerts.success('Занятие удалено.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось удалить занятие из расписания.'
    error.value = message
    alerts.error(message)
  }
}

function resetAssignmentForm(isTest: boolean) {
  const target = isTest ? testForm : assignmentForm
  target.title = ''
  target.description = ''
  target.due_date = ''
  target.max_score = '100'
  target.lesson = ''
  if (editingAssignmentIsTest.value === isTest) {
    editingAssignmentId.value = null
    editingAssignmentIsTest.value = null
  }
  resetQuestionForm()
}

function resetQuestionForm() {
  questionForm.text = ''
  questionForm.question_type = 'text'
  questionForm.choices = ''
  questionForm.correct_answer = ''
  questionForm.points = '1'
  questionForm.order = ''
}

const questionChoices = computed(() => questionForm.choices
  .split('\n')
  .map((choice) => choice.trim())
  .filter(Boolean))

function setCorrectAnswer(choice: string, event: Event) {
  const checked = (event.target as HTMLInputElement).checked
  if (questionForm.question_type === 'single') {
    questionForm.correct_answer = choice
    return
  }
  const selected = questionForm.correct_answer.split('\n').filter(Boolean)
  questionForm.correct_answer = checked
    ? [...new Set([...selected, choice])].join('\n')
    : selected.filter((item) => item !== choice).join('\n')
}

function editAssignment(assignment: Assignment) {
  editingAssignmentId.value = assignment.id
  editingAssignmentIsTest.value = assignment.is_test
  const target = assignment.is_test ? testForm : assignmentForm
  target.title = assignment.title
  target.description = assignment.description
  target.due_date = assignment.due_date ? new Date(assignment.due_date).toISOString().slice(0, 16) : ''
  target.max_score = String(assignment.max_score)
  target.lesson = assignment.lesson ? String(assignment.lesson) : ''
  resetQuestionForm()
  error.value = ''
}

async function loadAssignments() {
  const { data } = await http.get(`/teacher/courses/${courseId.value}/assignments/`)
  assignments.value = data
}

async function saveAssignment(isTest: boolean) {
  const target = isTest ? testForm : assignmentForm
  if (!target.title.trim()) {
    error.value = 'Укажите название задания или теста.'
    return
  }
  assignmentSaving.value = true
  error.value = ''
  try {
    const isEditing = editingAssignmentId.value !== null && editingAssignmentIsTest.value === isTest
    const payload = {
      title: target.title,
      description: target.description,
      is_test: isTest,
      due_date: target.due_date ? new Date(target.due_date).toISOString() : null,
      max_score: target.max_score,
      lesson: target.lesson,
    }
    if (isEditing) {
      await http.patch(`/teacher/courses/${courseId.value}/assignments/${editingAssignmentId.value}/`, payload)
    } else {
      await http.post(`/teacher/courses/${courseId.value}/assignments/`, payload)
    }
    resetAssignmentForm(isTest)
    await loadAssignments()
    alerts.success(isEditing ? 'Задание изменено.' : (isTest ? 'Тест создан.' : 'Задание создано.'))
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось сохранить задание.'
    error.value = message
    alerts.error(message)
  } finally {
    assignmentSaving.value = false
  }
}

async function deleteAssignment(assignment: Assignment) {
  if (!window.confirm(`Удалить «${assignment.title}»?`)) return
  try {
    await http.delete(`/teacher/courses/${courseId.value}/assignments/${assignment.id}/`)
    await loadAssignments()
    alerts.success(assignment.is_test ? 'Тест удалён.' : 'Задание удалено.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось удалить задание.'
    error.value = message
    alerts.error(message)
  }
}

async function createQuestion(assignment: Assignment) {
  if (!questionForm.text.trim()) {
    error.value = 'Укажите текст вопроса.'
    return
  }
  try {
    const choices = questionForm.choices
      .split('\n')
      .map((item) => item.trim())
      .filter(Boolean)
    if (questionForm.question_type !== 'text' && choices.length === 0) {
      error.value = 'Добавьте варианты ответа для вопроса.'
      return
    }
    if (questionForm.question_type !== 'text' && !questionForm.correct_answer.trim()) {
      error.value = 'Выберите правильный ответ из вариантов.'
      return
    }
    await http.post(`/teacher/courses/${courseId.value}/assignments/${assignment.id}/questions/`, {
      text: questionForm.text,
      question_type: questionForm.question_type,
      choices,
      correct_answer: questionForm.question_type === 'multiple'
        ? questionForm.correct_answer.split('\n').map((item) => item.trim()).filter(Boolean)
        : questionForm.correct_answer,
      points: questionForm.points,
      order: questionForm.order,
    })
    resetQuestionForm()
    await loadAssignments()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось добавить вопрос.'
  }
}

async function deleteQuestion(assignment: Assignment, question: AssignmentQuestion) {
  if (!window.confirm('Удалить этот вопрос?')) return
  try {
    await http.delete(`/teacher/courses/${courseId.value}/assignments/${assignment.id}/questions/${question.id}/`)
    await loadAssignments()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось удалить вопрос.'
  }
}

onMounted(loadCourse)
onBeforeUnmount(() => {
  if (lessonFeedbackTimer) window.clearTimeout(lessonFeedbackTimer)
})
</script>

<template>
  <DefaultLayout>
    <div
      v-if="lessonFeedback"
      class="fixed right-5 top-20 z-[60] w-[min(24rem,calc(100vw-2.5rem))] rounded-xl border p-4 shadow-xl"
      :class="lessonFeedback.kind === 'success'
        ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
        : 'border-red-200 bg-red-50 text-red-900'"
      :role="lessonFeedback.kind === 'success' ? 'status' : 'alert'"
      aria-live="polite"
    >
      <p class="font-semibold">{{ lessonFeedback.message }}</p>
    </div>
    <div class="mx-auto max-w-3xl">
      <button type="button" class="text-sm font-semibold text-indigo-600 hover:text-indigo-800" @click="router.push('/dashboard')">
        ← Назад к моим курсам
      </button>

      <article class="mt-4 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header class="border-b border-slate-200 px-4 py-5 sm:px-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Редактирование курса</p>
          <h1 class="mt-1 text-3xl font-bold">{{ form.title || 'Курс' }}</h1>
        </header>

        <p v-if="loading" class="p-4 text-slate-500 sm:p-6">Загрузка курса...</p>
        <form v-else class="grid gap-5 p-4 sm:p-6" @submit.prevent="saveCourse">
          <p v-if="error" class="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{{ error }}</p>
          <label>
            <span class="text-sm font-medium">Название</span>
            <input v-model="form.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
          </label>
          <label>
            <span class="text-sm font-medium">Описание</span>
            <textarea v-model="form.description" rows="5" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5"></textarea>
          </label>
          <div class="grid gap-4 sm:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Дата начала</span>
              <input v-model="form.start_date" type="date" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
            <label>
              <span class="text-sm font-medium">Дата окончания</span>
              <input v-model="form.end_date" type="date" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
            <label>
              <span class="text-sm font-medium">Формат</span>
              <select v-model="form.format" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5">
                <option value="online">Онлайн</option>
                <option value="offline">Офлайн</option>
              </select>
            </label>
            <label v-if="form.format === 'offline'">
              <span class="text-sm font-medium">Адрес проведения</span>
              <input v-model="form.address" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
          </div>
          <label>
            <span class="text-sm font-medium">Новая обложка</span>
            <input type="file" accept="image/*" class="mt-2 block w-full text-sm" @change="onCoverChange" />
          </label>
          <div class="flex justify-end gap-3 border-t border-slate-100 pt-5">
            <button type="button" class="rounded-lg border border-slate-300 px-5 py-2.5 font-semibold" @click="router.push('/dashboard')">Отмена</button>
            <button type="submit" :disabled="saving" class="rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60">
              {{ saving ? 'Сохранение...' : 'Сохранить изменения' }}
            </button>
          </div>
        </form>
      </article>

      <article class="mt-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header class="border-b border-slate-200 px-4 py-5 sm:px-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Уроки курса</p>
          <h2 class="mt-1 text-2xl font-bold">{{ editingLessonId ? 'Редактировать урок' : 'Создать урок' }}</h2>
        </header>

        <form v-if="!loading" class="grid gap-4 p-4 sm:p-6" @submit.prevent="saveLesson">
          <div class="grid gap-4 sm:grid-cols-[1fr_120px]">
            <label>
              <span class="text-sm font-medium">Название урока</span>
              <input v-model="lessonForm.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
            <label>
              <span class="text-sm font-medium">Порядок</span>
              <input v-model="lessonForm.order" type="number" min="1" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
          </div>
          <label>
            <span class="text-sm font-medium">Материал урока</span>
            <textarea v-model="lessonForm.content" rows="4" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5"></textarea>
          </label>
          <label>
            <span class="text-sm font-medium">PDF-файл</span>
            <input type="file" accept="application/pdf" class="mt-2 block w-full text-sm" @change="onLessonPdfChange" />
          </label>
          <div class="flex gap-3">
            <button v-if="editingLessonId" type="button" class="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold" @click="resetLessonForm">Отмена</button>
            <button type="submit" :disabled="lessonSaving" class="rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60">
              {{ lessonSaving ? 'Сохранение...' : editingLessonId ? 'Сохранить урок' : 'Добавить урок' }}
            </button>
          </div>
        </form>

        <div class="border-t border-slate-100 p-4 sm:p-6">
          <div v-if="lessons.length" class="grid gap-3">
            <article v-for="lesson in lessons" :key="lesson.id" class="flex flex-col gap-3 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p class="font-bold">{{ lesson.order }}. {{ lesson.title }}</p>
                <p v-if="lesson.content" class="mt-1 text-sm text-slate-600">{{ lesson.content }}</p>
                <a v-if="lesson.pdf" :href="lesson.pdf" target="_blank" rel="noopener" class="mt-2 inline-block text-sm text-indigo-600 underline">Открыть PDF</a>
              </div>
              <div class="flex gap-3 text-sm">
                <button type="button" class="font-semibold text-indigo-600" @click="editLesson(lesson)">Редактировать</button>
                <button type="button" class="font-semibold text-red-600" @click="deleteLesson(lesson)">Удалить</button>
              </div>
            </article>
          </div>
          <p v-else class="text-sm text-slate-500">Уроков пока нет.</p>
        </div>
      </article>

      <article class="mt-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header class="border-b border-slate-200 px-4 py-5 sm:px-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Расписание</p>
          <h2 class="mt-1 text-2xl font-bold">Добавить занятие</h2>
        </header>
        <form v-if="!loading" class="grid gap-4 p-4 sm:p-6" @submit.prevent="saveSchedule">
          <label>
            <span class="text-sm font-medium">Название занятия</span>
            <input v-model="scheduleForm.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
          </label>
          <div class="grid gap-4 md:grid-cols-3">
            <label>
              <span class="text-sm font-medium">Дата</span>
              <input v-model="scheduleForm.date" type="date" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
            <label>
              <span class="text-sm font-medium">Начало</span>
              <input v-model="scheduleForm.start_time" type="time" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
            <label>
              <span class="text-sm font-medium">Окончание</span>
              <input v-model="scheduleForm.end_time" type="time" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
          </div>
          <div class="grid gap-4 md:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Место проведения</span>
              <input v-model="scheduleForm.location" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
            <label>
              <span class="text-sm font-medium">Ссылка на онлайн-занятие</span>
              <input v-model="scheduleForm.online_link" type="url" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
          </div>
          <label>
            <span class="text-sm font-medium">Связать с уроком</span>
            <select v-model="scheduleForm.lesson" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5">
              <option value="">Не связывать с уроком</option>
              <option v-for="lesson in lessons" :key="lesson.id" :value="String(lesson.id)">
                {{ lesson.order }}. {{ lesson.title }}
              </option>
            </select>
          </label>
          <button type="submit" :disabled="scheduleSaving" class="w-fit rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60">
            {{ scheduleSaving ? 'Сохранение...' : 'Добавить в расписание' }}
          </button>
        </form>
        <div class="border-t border-slate-100 p-4 sm:p-6">
          <div v-if="schedule.length" class="grid gap-3">
            <article v-for="item in schedule" :key="item.id" class="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-4">
              <div>
                <p class="font-semibold">{{ item.title }}</p>
                <p class="mt-1 text-sm text-slate-600">{{ item.date }} · {{ item.start_time.slice(0, 5) }}–{{ item.end_time.slice(0, 5) }}</p>
                <p v-if="item.location" class="text-sm text-slate-600">{{ item.location }}</p>
                <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="text-sm text-indigo-600 underline">Открыть онлайн-занятие</a>
              </div>
              <button type="button" class="text-sm font-semibold text-red-600" @click="deleteSchedule(item)">Удалить</button>
            </article>
          </div>
          <p v-else class="text-sm text-slate-500">Занятия пока не добавлены.</p>
        </div>
      </article>

      <article class="mt-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header class="border-b border-slate-200 px-4 py-5 sm:px-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Задания</p>
          <h2 class="mt-1 text-2xl font-bold">{{ editingAssignmentId !== null && editingAssignmentIsTest === false ? 'Редактировать задание' : 'Создать задание' }}</h2>
        </header>
        <form v-if="!loading" class="grid gap-4 p-4 sm:p-6" @submit.prevent="saveAssignment(false)">
          <div class="grid gap-4 sm:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Название</span>
              <input v-model="assignmentForm.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
            <label>
              <span class="text-sm font-medium">Максимальный балл</span>
              <input v-model="assignmentForm.max_score" type="number" min="1" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
          </div>
          <label>
            <span class="text-sm font-medium">Описание</span>
            <textarea v-model="assignmentForm.description" rows="3" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5"></textarea>
          </label>
          <div class="grid gap-4 sm:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Срок сдачи</span>
              <input v-model="assignmentForm.due_date" type="datetime-local" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
            <label>
              <span class="text-sm font-medium">Привязать к уроку</span>
              <select v-model="assignmentForm.lesson" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5">
                <option value="">Не привязано</option>
                <option v-for="lesson in lessons" :key="lesson.id" :value="String(lesson.id)">{{ lesson.order }}. {{ lesson.title }}</option>
              </select>
            </label>
          </div>
          <div class="flex gap-3">
            <button v-if="editingAssignmentId !== null && editingAssignmentIsTest === false" type="button" class="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold" @click="resetAssignmentForm(false)">Отмена</button>
            <button type="submit" :disabled="assignmentSaving" class="rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60">
              {{ assignmentSaving ? 'Сохранение...' : editingAssignmentId !== null && editingAssignmentIsTest === false ? 'Сохранить изменения' : 'Создать задание' }}
            </button>
          </div>
        </form>
        <div class="border-t border-slate-100 p-4 sm:p-6">
          <div v-if="assignments.some((item) => !item.is_test)" class="grid gap-3">
            <article v-for="assignment in assignments.filter((item) => !item.is_test)" :key="assignment.id" class="rounded-xl border border-slate-200 p-4">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <p class="font-bold">{{ assignment.title }}</p>
                  <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
                  <p class="mt-2 text-xs text-slate-500">Максимальный балл: {{ assignment.max_score }}</p>
                </div>
                <div class="flex gap-3 text-sm">
                  <button type="button" class="font-semibold text-indigo-600" @click="editAssignment(assignment)">Редактировать</button>
                  <button type="button" class="font-semibold text-red-600" @click="deleteAssignment(assignment)">Удалить</button>
                </div>
              </div>
            </article>
          </div>
          <p v-else class="text-sm text-slate-500">Заданий пока нет.</p>
        </div>
      </article>

      <article class="mt-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header class="border-b border-slate-200 px-4 py-5 sm:px-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Тесты</p>
          <h2 class="mt-1 text-2xl font-bold">{{ editingAssignmentId !== null && editingAssignmentIsTest === true ? 'Редактировать тест' : 'Создать тест' }}</h2>
        </header>
        <form v-if="!loading" class="grid gap-4 p-4 sm:p-6" @submit.prevent="saveAssignment(true)">
          <div class="grid gap-4 sm:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Название теста</span>
              <input v-model="testForm.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" required />
            </label>
            <label>
              <span class="text-sm font-medium">Максимальный балл</span>
              <input v-model="testForm.max_score" type="number" min="1" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
          </div>
          <label>
            <span class="text-sm font-medium">Описание теста</span>
            <textarea v-model="testForm.description" rows="3" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5"></textarea>
          </label>
          <div class="grid gap-4 sm:grid-cols-2">
            <label>
              <span class="text-sm font-medium">Срок сдачи</span>
              <input v-model="testForm.due_date" type="datetime-local" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5" />
            </label>
            <label>
              <span class="text-sm font-medium">Привязать к уроку</span>
              <select v-model="testForm.lesson" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2.5">
                <option value="">Не привязано</option>
                <option v-for="lesson in lessons" :key="lesson.id" :value="String(lesson.id)">{{ lesson.order }}. {{ lesson.title }}</option>
              </select>
            </label>
          </div>
          <div class="flex gap-3">
            <button v-if="editingAssignmentId !== null && editingAssignmentIsTest === true" type="button" class="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold" @click="resetAssignmentForm(true)">Отмена</button>
            <button type="submit" :disabled="assignmentSaving" class="rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60">
              {{ assignmentSaving ? 'Сохранение...' : editingAssignmentId !== null && editingAssignmentIsTest === true ? 'Сохранить изменения' : 'Создать тест' }}
            </button>
          </div>
        </form>
        <div class="border-t border-slate-100 p-4 sm:p-6">
          <div v-if="assignments.some((item) => item.is_test)" class="grid gap-4">
            <article v-for="assignment in assignments.filter((item) => item.is_test)" :key="assignment.id" class="rounded-xl border border-slate-200 p-4">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <p class="font-bold">{{ assignment.title }}</p>
                  <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
                  <p class="mt-2 text-xs text-slate-500">Максимальный балл: {{ assignment.max_score }}</p>
                </div>
                <div class="flex gap-3 text-sm">
                  <button type="button" class="font-semibold text-indigo-600" @click="editAssignment(assignment)">Редактировать</button>
                  <button type="button" class="font-semibold text-red-600" @click="deleteAssignment(assignment)">Удалить</button>
                </div>
              </div>
              <div class="mt-4 border-t border-slate-100 pt-4">
                <p class="text-sm font-semibold">Вопросы теста</p>
                <div v-if="assignment.questions.length" class="mt-3 grid gap-2">
                  <div v-for="question in assignment.questions" :key="question.id" class="flex items-start justify-between gap-3 rounded-lg bg-slate-50 p-3">
                    <div>
                      <p class="text-sm font-medium">{{ question.order }}. {{ question.text }}</p>
                      <p class="mt-1 text-xs text-slate-500">
                        {{ question.question_type === 'text' ? 'Текстовый ответ' : question.question_type === 'single' ? 'Один вариант' : 'Несколько вариантов' }} · {{ question.points }} балл.
                      </p>
                      <p v-if="question.choices.length" class="mt-1 text-xs text-slate-500">{{ question.choices.join(' · ') }}</p>
                    </div>
                    <button type="button" class="text-xs font-semibold text-red-600" @click="deleteQuestion(assignment, question)">Удалить</button>
                  </div>
                </div>
                <p v-else class="mt-2 text-sm text-slate-500">В тесте пока нет вопросов.</p>
                <div class="mt-4 grid gap-3 rounded-lg border border-slate-200 p-4">
                  <label>
                    <span class="text-sm font-medium">Текст вопроса</span>
                    <input v-model="questionForm.text" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
                  </label>
                  <label>
                    <span class="text-sm font-medium">Тип вопроса</span>
                    <select v-model="questionForm.question_type" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2">
                      <option value="text">Текстовый ответ</option>
                      <option value="single">Один вариант</option>
                      <option value="multiple">Несколько вариантов</option>
                    </select>
                  </label>
                  <label v-if="questionForm.question_type !== 'text'">
                    <span class="text-sm font-medium">Варианты ответа (каждый с новой строки)</span>
                    <textarea v-model="questionForm.choices" rows="3" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2"></textarea>
                  </label>
                  <fieldset v-if="questionForm.question_type !== 'text'" class="rounded-lg bg-slate-50 p-3">
                    <legend class="px-1 text-sm font-medium">Выберите правильный ответ</legend>
                    <p v-if="questionChoices.length === 0" class="text-sm text-slate-500">Сначала добавьте варианты ответа.</p>
                    <label v-for="choice in questionChoices" :key="choice" class="mt-2 flex items-center gap-2 text-sm">
                      <input
                        :type="questionForm.question_type === 'single' ? 'radio' : 'checkbox'"
                        :name="`correct-answer-${assignment.id}`"
                        :value="choice"
                        :checked="questionForm.question_type === 'single'
                          ? questionForm.correct_answer === choice
                          : questionForm.correct_answer.split('\n').includes(choice)"
                        @change="setCorrectAnswer(choice, $event)"
                      />
                      {{ choice }}
                    </label>
                  </fieldset>
                  <label v-else>
                    <span class="text-sm font-medium">Правильный ответ</span>
                    <input v-model="questionForm.correct_answer" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
                  </label>
                  <div class="grid gap-3 sm:grid-cols-2">
                    <label>
                      <span class="text-sm font-medium">Баллы</span>
                      <input v-model="questionForm.points" type="number" min="1" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
                    </label>
                    <label>
                      <span class="text-sm font-medium">Порядок</span>
                      <input v-model="questionForm.order" type="number" min="1" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
                    </label>
                  </div>
                  <button type="button" class="w-fit rounded-lg border border-indigo-300 px-4 py-2 text-sm font-semibold text-indigo-700" @click="createQuestion(assignment)">
                    Добавить вопрос
                  </button>
                </div>
              </div>
            </article>
          </div>
          <p v-else class="text-sm text-slate-500">Тестов пока нет.</p>
        </div>
      </article>
    </div>
  </DefaultLayout>
</template>
