<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import http from '../api/http'
import DefaultLayout from '../layouts/DefaultLayout.vue'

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

interface Plan {
  id: number
  title: string
  description: string
  start_date: string | null
  end_date: string | null
  order: number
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

const route = useRoute()
const courseId = computed(() => Number(route.params.id))
const course = ref<Course | null>(null)
const lessons = ref<Lesson[]>([])
const plans = ref<Plan[]>([])
const schedule = ref<ScheduleItem[]>([])
const assignments = ref<Assignment[]>([])
const answers = reactive<Record<number, Record<number, string | string[]>>>({})
const textAnswers = reactive<Record<number, string>>({})
const files = reactive<Record<number, File | null>>({})
const error = ref('')
const loading = ref(true)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [coursesResponse, lessonsResponse, plansResponse, scheduleResponse, assignmentsResponse] = await Promise.all([
      http.get('/student/courses/'),
      http.get(`/courses/${courseId.value}/lessons/`),
      http.get(`/courses/${courseId.value}/plans/`),
      http.get(`/courses/${courseId.value}/schedule/`),
      http.get(`/courses/${courseId.value}/assignments/`),
    ])
    course.value = (coursesResponse.data as Course[]).find((item) => item.id === courseId.value) || null
    if (!course.value) {
      error.value = 'Курс не найден.'
      return
    }
    lessons.value = lessonsResponse.data
    plans.value = plansResponse.data
    schedule.value = scheduleResponse.data
    assignments.value = assignmentsResponse.data
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить курс.'
  } finally {
    loading.value = false
  }
}

async function completeLesson(lesson: Lesson) {
  try {
    await http.post(`/lessons/${lesson.id}/complete/`)
    await load()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось отметить урок.'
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
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось отправить ответ.'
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
      <div class="p-6">
        <h1 class="text-3xl font-bold">{{ course.title }}</h1>
        <p class="mt-2 text-slate-600">{{ course.description || 'Описание не указано' }}</p>

        <div class="mt-6 grid gap-4 md:grid-cols-2">
          <section class="rounded-xl border border-slate-200 p-5">
            <h2 class="font-bold">План курса</h2>
            <div v-for="plan in plans" :key="plan.id" class="mt-3 border-t border-slate-100 pt-3 first:border-0 first:pt-0">
              <p class="font-medium">{{ plan.order }}. {{ plan.title }}</p>
              <p v-if="plan.description" class="mt-1 text-sm text-slate-600">{{ plan.description }}</p>
            </div>
            <p v-if="plans.length === 0" class="mt-3 text-sm text-slate-500">План пока не добавлен.</p>
          </section>

          <section class="rounded-xl border border-slate-200 p-5">
            <h2 class="font-bold">Расписание</h2>
            <div v-for="item in schedule" :key="item.id" class="mt-3 border-t border-slate-100 pt-3 first:border-0 first:pt-0">
              <p class="font-medium">{{ item.title }}</p>
              <p class="mt-1 text-sm text-slate-600">{{ item.date }} · {{ item.start_time }}–{{ item.end_time }}</p>
              <p v-if="item.location" class="text-sm text-slate-600">{{ item.location }}</p>
              <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="text-sm text-indigo-600 underline">Онлайн-ссылка</a>
            </div>
            <p v-if="schedule.length === 0" class="mt-3 text-sm text-slate-500">Расписание пока не добавлено.</p>
          </section>
        </div>

        <section class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="font-bold">Материалы и уроки</h2>
          <div v-for="lesson in lessons" :key="lesson.id" class="mt-3 rounded-lg bg-slate-50 p-4">
            <div class="flex items-start justify-between gap-3">
              <div><p class="font-semibold">{{ lesson.order }}. {{ lesson.title }}</p><p v-if="lesson.content" class="mt-2 text-sm text-slate-600">{{ lesson.content }}</p></div>
              <span v-if="lesson.completed" class="rounded-full bg-emerald-100 px-2 py-1 text-xs font-semibold text-emerald-700">Завершён</span>
            </div>
            <a v-if="lesson.pdf" :href="lesson.pdf" target="_blank" rel="noopener" class="mt-3 inline-block text-sm text-indigo-600 underline">Просмотреть PDF</a>
            <button v-if="!lesson.completed" type="button" class="mt-3 block rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white" @click="completeLesson(lesson)">Отметить завершённым</button>
          </div>
          <p v-if="lessons.length === 0" class="mt-3 text-sm text-slate-500">В этом курсе пока нет уроков.</p>
        </section>

        <section class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="font-bold">Задания и тесты</h2>
          <div v-for="assignment in assignments" :key="assignment.id" class="mt-3 rounded-lg bg-slate-50 p-4">
            <p class="font-medium">{{ assignment.is_test ? 'Тест' : 'Задание' }}: {{ assignment.title }}</p>
            <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
            <p class="mt-1 text-xs text-slate-500">Макс. балл: {{ assignment.max_score }}</p>
            <div v-if="assignment.submission" class="mt-3 rounded-lg border border-slate-200 bg-white p-3 text-sm">
              <p>Статус: {{ assignment.submission.status === 'graded' ? 'Проверено' : 'Отправлено на проверку' }}</p>
              <p v-if="assignment.submission.grade" class="mt-1">Балл: {{ assignment.submission.grade.score }} / {{ assignment.max_score }}</p>
              <p v-if="assignment.submission.grade?.feedback" class="mt-1 text-slate-600">Комментарий: {{ assignment.submission.grade.feedback }}</p>
            </div>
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
          </div>
          <p v-if="assignments.length === 0" class="mt-3 text-sm text-slate-500">Заданий пока нет.</p>
        </section>
      </div>
    </article>
  </DefaultLayout>
</template>
