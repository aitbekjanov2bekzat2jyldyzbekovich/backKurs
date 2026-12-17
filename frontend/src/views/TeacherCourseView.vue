<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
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
  is_blocked: boolean
}

interface Lesson {
  id: number
  title: string
  content: string
  pdf: string | null
  order: number
}

interface Plan {
  id: number
  title: string
  description: string
  start_date: string | null
  end_date: string | null
  order: number
}

interface Assignment {
  id: number
  title: string
  description: string
  is_test: boolean
  due_date: string | null
  max_score: number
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

const route = useRoute()
const router = useRouter()
const alerts = useAlertStore()
const courseId = computed(() => Number(route.params.id))
const course = ref<Course | null>(null)
const lessons = ref<Lesson[]>([])
const plans = ref<Plan[]>([])
const assignments = ref<Assignment[]>([])
const schedule = ref<ScheduleItem[]>([])
const loading = ref(true)
const error = ref('')
const inviteUrl = ref('')
const inviteLoading = ref(false)
const copied = ref(false)
const inviteError = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [coursesResponse, lessonsResponse, plansResponse, assignmentsResponse, scheduleResponse] = await Promise.all([
      http.get('/teacher/courses/'),
      http.get(`/teacher/courses/${courseId.value}/lessons/`),
      http.get(`/teacher/courses/${courseId.value}/plans/`),
      http.get(`/teacher/courses/${courseId.value}/assignments/`),
      http.get(`/teacher/courses/${courseId.value}/schedule/`),
    ])
    course.value = (coursesResponse.data as Course[]).find((item) => item.id === courseId.value) || null
    if (!course.value) {
      error.value = 'Курс не найден.'
      return
    }
    lessons.value = lessonsResponse.data
    plans.value = plansResponse.data
    assignments.value = assignmentsResponse.data
    schedule.value = scheduleResponse.data
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить курс.'
  } finally {
    loading.value = false
  }
}

async function createCourseLink() {
  inviteLoading.value = true
  inviteError.value = ''
  copied.value = false
  try {
    const { data } = await http.post(`/teacher/courses/${courseId.value}/invites/`, {})
    inviteUrl.value = `${window.location.origin}/invite/${data.code}`
    alerts.success('Ссылка-приглашение создана.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось создать ссылку на курс.'
    inviteError.value = message
    alerts.error(message)
  } finally {
    inviteLoading.value = false
  }
}

async function copyCourseLink() {
  try {
    await navigator.clipboard.writeText(inviteUrl.value)
    copied.value = true
    alerts.success('Ссылка скопирована.')
  } catch {
    const message = 'Не удалось скопировать ссылку.'
    inviteError.value = message
    alerts.error(message)
  }
}

onMounted(load)
</script>

<template>
  <DefaultLayout>
    <button type="button" class="text-sm font-semibold text-indigo-600 hover:text-indigo-800" @click="router.push('/dashboard')">
      ← Назад к моим курсам
    </button>

    <p v-if="loading" class="mt-6 text-slate-500">Загрузка курса...</p>
    <p v-else-if="error" class="mt-6 rounded-lg bg-red-50 px-4 py-3 text-red-700">{{ error }}</p>

    <div v-else-if="course" class="mt-5 grid items-start gap-6 lg:grid-cols-[250px_minmax(0,1fr)]">
      <aside class="h-fit rounded-2xl border border-slate-200 bg-white p-4 shadow-sm md:sticky md:top-24">
        <p class="px-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Разделы курса</p>
        <nav class="mt-3 grid gap-1" aria-label="Навигация по курсу">
          <a href="#course-info" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Информация о курсе</a>
          <a v-if="plans.length" href="#course-plan" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">План уроков</a>
          <a href="#course-schedule" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Расписание</a>
          <a href="#course-lessons" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Уроки</a>
          <a href="#course-assignments" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Задания и тесты</a>
          <RouterLink :to="`/teacher/courses/${course.id}/students`" class="flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">
            Ученики
          </RouterLink>
        </nav>
        <button type="button" class="mt-4 w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white"
          @click="router.push(`/courses/${course.id}/edit`)">
          Редактировать курс
        </button>
      </aside>

      <article class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-64 w-full object-cover" />
        <div v-else class="flex h-64 items-center justify-center bg-gradient-to-br from-indigo-500 to-violet-600 text-7xl font-bold text-white">
          {{ course.title.charAt(0).toUpperCase() }}
        </div>

        <div id="course-info" class="p-4 sm:p-6">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Курс</p>
            <h1 class="mt-1 text-3xl font-bold">{{ course.title }}</h1>
          </div>
          <div class="flex flex-wrap gap-2">
            <button type="button" class="rounded-lg border border-slate-300 px-5 py-2.5 font-semibold text-slate-700"
              :disabled="inviteLoading" @click="createCourseLink">
              {{ inviteLoading ? 'Создаём ссылку...' : 'Создать ссылку' }}
            </button>
          </div>
        </div>

        <p class="mt-4 text-slate-600">{{ course.description || 'Описание не указано' }}</p>
        <div v-if="inviteUrl" class="mt-4 flex flex-col gap-2 rounded-xl bg-indigo-50 p-4 sm:flex-row sm:items-center">
          <a :href="inviteUrl" class="min-w-0 flex-1 break-all text-sm font-medium text-indigo-700 underline">{{ inviteUrl }}</a>
          <button type="button" class="shrink-0 rounded-lg bg-white px-4 py-2 text-sm font-semibold text-indigo-700"
            @click="copyCourseLink">
            {{ copied ? 'Скопировано' : 'Копировать ссылку' }}
          </button>
        </div>
        <p v-if="inviteError" class="mt-3 text-sm text-red-600">{{ inviteError }}</p>
        <div class="mt-4 flex flex-wrap gap-3 text-sm">
          <span class="rounded-full bg-slate-100 px-3 py-1.5 font-medium">
            {{ course.format === 'online' ? 'Онлайн' : `Офлайн: ${course.address}` }}
          </span>
          <span v-if="course.start_date || course.end_date" class="rounded-full bg-slate-100 px-3 py-1.5">
            {{ course.start_date || '...' }} — {{ course.end_date || '...' }}
          </span>
        </div>

        <section v-if="plans.length" id="course-plan" class="mt-6 rounded-xl border border-slate-200 p-5">
          <h2 class="text-xl font-bold">План уроков</h2>
          <div class="mt-4 grid gap-3">
            <article v-for="plan in plans" :key="plan.id" class="rounded-lg bg-slate-50 p-4">
              <p class="font-semibold">{{ plan.order }}. {{ plan.title }}</p>
              <p v-if="plan.description" class="mt-1 text-sm text-slate-600">{{ plan.description }}</p>
              <p v-if="plan.start_date || plan.end_date" class="mt-2 text-xs text-slate-500">
                {{ plan.start_date || '...' }} — {{ plan.end_date || '...' }}
              </p>
            </article>
          </div>
        </section>

        <section id="course-schedule" class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="text-xl font-bold">Расписание</h2>
          <div v-if="schedule.length" class="mt-4 grid gap-3 sm:grid-cols-2">
            <article v-for="item in schedule" :key="item.id" class="rounded-lg bg-slate-50 p-4">
              <p class="font-semibold">{{ item.title }}</p>
              <p class="mt-2 text-sm text-slate-600">{{ item.date }} · {{ item.start_time.slice(0, 5) }}–{{ item.end_time.slice(0, 5) }}</p>
              <p v-if="item.location" class="text-sm text-slate-600">{{ item.location }}</p>
              <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="mt-2 inline-block text-sm text-indigo-600 underline">Открыть онлайн-занятие</a>
            </article>
          </div>
          <p v-else class="mt-3 text-sm text-slate-500">Занятия пока не добавлены.</p>
        </section>

        <section id="course-lessons" class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="text-xl font-bold">Уроки</h2>
          <div v-if="lessons.length" class="mt-4 grid gap-3">
            <article v-for="lesson in lessons" :key="lesson.id" class="rounded-lg bg-slate-50 p-4">
              <p class="font-semibold">{{ lesson.order }}. {{ lesson.title }}</p>
              <p v-if="lesson.content" class="mt-1 text-sm text-slate-600">{{ lesson.content }}</p>
              <a v-if="lesson.pdf" :href="lesson.pdf" target="_blank" rel="noopener" class="mt-3 inline-block text-sm font-semibold text-indigo-600 underline">
                Открыть PDF
              </a>
            </article>
          </div>
          <p v-else class="mt-3 text-sm text-slate-500">В курсе пока нет уроков.</p>
        </section>

        <section id="course-assignments" class="mt-5 rounded-xl border border-slate-200 p-5">
          <h2 class="text-xl font-bold">Задания</h2>
          <div v-if="assignments.length" class="mt-4 grid gap-3">
            <article v-for="assignment in assignments" :key="assignment.id" class="rounded-lg bg-slate-50 p-4">
              <p class="font-semibold">{{ assignment.is_test ? 'Тест' : 'Задание' }}: {{ assignment.title }}</p>
              <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
              <p class="mt-2 text-xs text-slate-500">Максимальный балл: {{ assignment.max_score }}</p>
            </article>
          </div>
          <p v-else class="mt-3 text-sm text-slate-500">В курсе пока нет заданий.</p>
        </section>

        </div>
      </article>
    </div>
  </DefaultLayout>
</template>
