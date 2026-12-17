<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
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
  is_blocked: boolean
}

interface Lesson {
  id: number
  title: string
  content: string
  pdf: string | null
  order: number
  completed: boolean
}

interface ScheduleItem {
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  location: string
  online_link: string
}

interface Assignment {
  id: number
  lesson: number | null
  title: string
  description: string
  is_test: boolean
  due_date: string | null
  max_score: number
  questions: Array<{
    id: number
    text: string
    question_type: 'text' | 'single' | 'multiple'
    choices: string[]
    points: number
    order: number
  }>
  submission?: {
    status: 'draft' | 'submitted' | 'graded'
    file: string | null
    grade: { score: string; feedback: string } | null
  } | null
}

interface AccordionGroup {
  id: number | 'unassigned'
  lesson: Lesson | null
  lessonIndex: number
  assignments: Assignment[]
}

const route = useRoute()
const alerts = useAlertStore()
const courseId = computed(() => Number(route.params.id))
const course = ref<Course | null>(null)
const lessons = ref<Lesson[]>([])
const schedule = ref<ScheduleItem[]>([])
const assignments = ref<Assignment[]>([])
const accordionGroups = computed<AccordionGroup[]>(() => {
  const lessonGroups: AccordionGroup[] = lessons.value.map((lesson, lessonIndex) => ({
    id: lesson.id,
    lesson,
    lessonIndex,
    assignments: assignments.value.filter((assignment) => assignment.lesson === lesson.id),
  }))
  const unassigned = assignments.value.filter((assignment) => assignment.lesson === null)
  if (unassigned.length) {
    lessonGroups.push({
      id: 'unassigned',
      lesson: null,
      lessonIndex: -1,
      assignments: unassigned,
    })
  }
  return lessonGroups
})
const openLessonId = ref<number | 'unassigned' | null>(null)
const answers = reactive<Record<number, Record<number, string | string[]>>>({})
const textAnswers = reactive<Record<number, string>>({})
const files = reactive<Record<number, File | null>>({})
const error = ref('')
const loading = ref(true)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [coursesResponse, lessonsResponse, scheduleResponse, assignmentsResponse] = await Promise.all([
      http.get('/student/courses/'),
      http.get(`/courses/${courseId.value}/lessons/`),
      http.get(`/courses/${courseId.value}/schedule/`),
      http.get(`/courses/${courseId.value}/assignments/`),
    ])
    course.value = (coursesResponse.data as Course[]).find((item) => item.id === courseId.value) || null
    if (!course.value) {
      error.value = 'Курс не найден.'
      return
    }
    lessons.value = lessonsResponse.data
    schedule.value = scheduleResponse.data
    assignments.value = assignmentsResponse.data
    if (!accordionGroups.value.some((group) => group.id === openLessonId.value)) {
      openLessonId.value = accordionGroups.value[0]?.id ?? null
    }
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить курс.'
  } finally {
    loading.value = false
  }
}

function getLessonAssignments(lessonId: number) {
  return assignments.value.filter((assignment) => assignment.lesson === lessonId)
}

function isAssignmentCompleted(assignment: Assignment) {
  return assignment.submission?.status === 'submitted' || assignment.submission?.status === 'graded'
}

function isLessonCompleted(lesson: Lesson) {
  const lessonAssignments = getLessonAssignments(lesson.id)
  return lessonAssignments.length
    ? lessonAssignments.every(isAssignmentCompleted)
    : lesson.completed
}

function canOpenLesson(index: number) {
  return index === 0 || lessons.value.slice(0, index).every(isLessonCompleted)
}

function toggleLesson(group: AccordionGroup) {
  if (group.lesson && !canOpenLesson(group.lessonIndex)) return
  openLessonId.value = openLessonId.value === group.id ? null : group.id
}

async function completeLesson(lesson: Lesson) {
  if (getLessonAssignments(lesson.id).length) return
  try {
    await http.post(`/lessons/${lesson.id}/complete/`)
    await load()
    alerts.success('Урок отмечен как пройденный.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось отметить урок.'
    error.value = message
    alerts.error(message)
  }
}

function setAnswer(assignmentId: number, questionId: number, value: string) {
  if (!answers[assignmentId]) answers[assignmentId] = {}
  answers[assignmentId][questionId] = value
}

function toggleAnswer(assignmentId: number, questionId: number, value: string, event: Event) {
  if (!answers[assignmentId]) answers[assignmentId] = {}
  const current = Array.isArray(answers[assignmentId][questionId])
    ? answers[assignmentId][questionId] as string[]
    : []
  const checked = (event.target as HTMLInputElement).checked
  answers[assignmentId][questionId] = checked
    ? [...current, value]
    : current.filter((item) => item !== value)
}

async function submitAssignment(assignment: Assignment) {
  const payload = new FormData()
  payload.append('answer', textAnswers[assignment.id] || '')
  payload.append('answers', JSON.stringify(answers[assignment.id] || {}))
  if (files[assignment.id]) payload.append('file', files[assignment.id] as File)
  try {
    await http.post(`/courses/${courseId.value}/assignments/${assignment.id}/submit/`, payload)
    await load()
    alerts.success('Ответ отправлен.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось отправить ответ.'
    error.value = message
    alerts.error(message)
  }
}

onMounted(load)
</script>

<template>
  <DefaultLayout>
    <RouterLink to="/dashboard" class="mb-5 inline-flex items-center text-sm font-semibold text-indigo-600 hover:text-indigo-800">
      ← Назад к курсам
    </RouterLink>

    <p v-if="loading" class="mt-6 text-slate-500">Загрузка курса...</p>
    <p v-else-if="error" class="mt-6 rounded-lg bg-red-50 px-4 py-3 text-red-700">{{ error }}</p>

    <article v-else-if="course" class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-64 w-full object-cover" />
      <div v-else class="flex h-64 items-center justify-center bg-gradient-to-br from-indigo-500 to-violet-600 text-7xl font-bold text-white">
        {{ course.title.charAt(0).toUpperCase() }}
      </div>
      <div class="p-4 sm:p-6">
        <h1 class="text-3xl font-bold">{{ course.title }}</h1>
        <p class="mt-2 text-slate-600">{{ course.description || 'Описание не указано' }}</p>

        <section class="mt-6 rounded-xl border border-slate-200 p-5">
          <h2 class="text-xl font-bold">Расписание</h2>
          <p v-if="course.start_date || course.end_date" class="mt-2 text-sm text-slate-600">
            Курс: {{ course.start_date || 'дата начала не указана' }} — {{ course.end_date || 'дата окончания не указана' }}
          </p>
          <div v-if="schedule.length" class="mt-4 grid gap-3 sm:grid-cols-2">
            <article v-for="item in schedule" :key="item.id" class="rounded-lg bg-slate-50 p-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <p class="font-semibold">{{ item.title }}</p>
                <span
                  class="rounded-full px-2.5 py-1 text-xs font-semibold"
                  :class="course.format === 'online' ? 'bg-indigo-100 text-indigo-700' : 'bg-emerald-100 text-emerald-700'"
                >
                  {{ course.format === 'online' ? 'Онлайн' : 'Офлайн' }}
                </span>
              </div>
              <p class="mt-2 text-sm text-slate-600">
                Дата: {{ new Date(`${item.date}T00:00:00`).toLocaleDateString('ru-RU') }}
              </p>
              <p class="text-sm text-slate-600">
                Время: {{ item.start_time.slice(0, 5) }}–{{ item.end_time.slice(0, 5) }}
              </p>
              <p v-if="item.location" class="mt-1 text-sm text-slate-600">Адрес: {{ item.location }}</p>
              <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="mt-2 inline-block text-sm text-indigo-600 underline">Ссылка на онлайн-занятие</a>
            </article>
          </div>
        </section>

        <section class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="font-bold">Материалы и уроки</h2>
          <div v-for="group in accordionGroups" :key="group.id" class="mt-3 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            <button
              type="button"
              class="flex w-full items-center justify-between gap-3 p-4 text-left transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-70"
              :disabled="!!group.lesson && !canOpenLesson(group.lessonIndex)"
              :aria-expanded="openLessonId === group.id"
              @click="toggleLesson(group)"
            >
              <span class="font-semibold">
                {{ group.lesson ? `${group.lesson.order}. ${group.lesson.title}` : 'Задания без урока' }}
              </span>
              <span class="flex shrink-0 items-center gap-2">
                <span
                  v-if="group.lesson"
                  class="rounded-full px-2 py-1 text-xs font-semibold"
                  :class="!canOpenLesson(group.lessonIndex)
                    ? 'bg-slate-200 text-slate-600'
                    : isLessonCompleted(group.lesson)
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-indigo-100 text-indigo-700'"
                >
                  {{ !canOpenLesson(group.lessonIndex) ? 'Закрыт' : isLessonCompleted(group.lesson) ? 'Завершён' : 'Доступен' }}
                </span>
                <span v-else class="rounded-full bg-indigo-100 px-2 py-1 text-xs font-semibold text-indigo-700">Дополнительные задания</span>
                <span aria-hidden="true" class="text-slate-500">{{ openLessonId === group.id ? '−' : '+' }}</span>
              </span>
            </button>
            <p v-if="group.lesson && !canOpenLesson(group.lessonIndex)" class="border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
              Завершите предыдущий урок, чтобы открыть этот.
            </p>
            <Transition name="lesson-panel">
              <div v-if="openLessonId === group.id" class="border-t border-slate-200">
                <div class="min-h-0 overflow-hidden bg-white p-4">
                  <template v-if="group.lesson">
                    <p v-if="group.lesson.content" class="whitespace-pre-wrap text-sm text-slate-600">{{ group.lesson.content }}</p>
                    <a v-if="group.lesson.pdf" :href="group.lesson.pdf" target="_blank" rel="noopener" class="mt-3 flex w-full items-center rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-indigo-700 underline decoration-indigo-300 underline-offset-2 transition hover:border-indigo-300 hover:bg-indigo-50">
                      {{ group.lesson.order }}. {{ group.lesson.title }}
                    </a>
                  </template>
                  <div v-if="group.lesson && !group.assignments.length && !group.lesson.completed" class="mt-4">
                    <p class="text-sm text-slate-500">Заданий к этому уроку нет.</p>
                    <button type="button" class="mt-3 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white" @click="completeLesson(group.lesson)">
                      Завершить урок и открыть следующий
                    </button>
                  </div>
                  <p v-if="group.lesson && group.assignments.length && !isLessonCompleted(group.lesson)" class="mt-4 text-xs text-slate-500">
                    Выполните все задания ниже, чтобы открыть следующий урок.
                  </p>
                  <article v-for="assignment in group.assignments" :key="assignment.id" class="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <p class="font-medium">{{ assignment.is_test ? 'Тест' : 'Задание' }}: {{ assignment.title }}</p>
                <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
                <p class="mt-1 text-xs text-slate-500">Макс. балл: {{ assignment.max_score }}</p>
                <div v-if="assignment.submission" class="mt-3 rounded-lg border border-slate-200 bg-white p-3 text-sm">
                  <p>Статус: {{ assignment.submission.status === 'graded' ? 'Проверено' : 'Отправлено на проверку' }}</p>
                  <p v-if="assignment.submission.grade" class="mt-1">Балл: {{ assignment.submission.grade.score }} / {{ assignment.max_score }}</p>
                  <p v-if="assignment.submission.grade?.feedback" class="mt-1 text-slate-600">Комментарий: {{ assignment.submission.grade.feedback }}</p>
                </div>
                <template v-if="assignment.submission?.status !== 'graded'">
                  <div v-if="assignment.is_test" class="mt-3 space-y-3">
                    <div v-for="question in assignment.questions" :key="question.id" class="rounded-lg border border-slate-200 bg-white p-3">
                      <p class="text-sm font-medium">{{ question.order }}. {{ question.text }} <span class="text-slate-500">({{ question.points }} балл.)</span></p>
                      <input v-if="question.question_type === 'text'" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" @input="setAnswer(assignment.id, question.id, ($event.target as HTMLInputElement).value)" />
                      <div v-else-if="question.question_type === 'single'" class="mt-2 space-y-1">
                        <label v-for="choice in question.choices" :key="choice" class="flex items-center gap-2 text-sm">
                          <input type="radio" :name="`q-${question.id}`" :value="choice" @change="setAnswer(assignment.id, question.id, choice)" />{{ choice }}
                        </label>
                      </div>
                      <div v-else class="mt-2 space-y-1">
                        <label v-for="choice in question.choices" :key="choice" class="flex items-center gap-2 text-sm">
                          <input type="checkbox" :value="choice" @change="toggleAnswer(assignment.id, question.id, choice, $event)" />{{ choice }}
                        </label>
                      </div>
                    </div>
                  </div>
                  <textarea v-else v-model="textAnswers[assignment.id]" rows="3" class="mt-3 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Введите ответ"></textarea>
                  <label class="mt-3 block text-sm">Файл ответа<input type="file" class="mt-1 block text-sm" @change="files[assignment.id] = ($event.target as HTMLInputElement).files?.[0] || null" /></label>
                  <button type="button" class="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" @click="submitAssignment(assignment)">Отправить</button>
                </template>
                <p v-else class="mt-3 rounded-lg bg-emerald-50 p-3 text-sm font-medium text-emerald-700">
                  Работа проверена. Повторная отправка недоступна.
                </p>
                  </article>
                </div>
              </div>
            </Transition>
          </div>
          <p v-if="!accordionGroups.length" class="mt-3 text-sm text-slate-500">В этом курсе пока нет уроков и заданий.</p>
        </section>

      </div>
    </article>
  </DefaultLayout>
</template>
