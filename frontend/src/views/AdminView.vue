<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import http from '../api/http'
import DefaultLayout from '../layouts/DefaultLayout.vue'
import { useAlertStore } from '../stores/alert'

type Tab = 'stats' | 'users' | 'courses' | 'grades'

interface AdminUser {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  role: 'admin' | 'teacher' | 'student'
  is_active: boolean
  date_joined: string
}

interface AdminCourse {
  id: number
  title: string
  description: string
  is_blocked: boolean
  created_at: string
  start_date: string | null
  end_date: string | null
  teacher: { id: number; username: string }
  enrollment_count: number
}

interface AdminGrade {
  id: number
  score: string
  feedback: string
  student: { id: number; username: string }
  assignment: { id: number; title: string }
}

const tab = ref<Tab>('stats')
const stats = ref<Record<string, number>>({})
const users = ref<AdminUser[]>([])
const alerts = useAlertStore()
const courses = ref<AdminCourse[]>([])
const grades = ref<AdminGrade[]>([])
const error = ref('')
const teacher = reactive({
  username: '',
  email: '',
  password: '',
  first_name: '',
  last_name: '',
})

let expirationTimer: ReturnType<typeof setInterval> | undefined

const totalParticipants = computed(() =>
  courses.value.reduce((sum, course) => sum + course.enrollment_count, 0),
)
const averageParticipants = computed(() =>
  courses.value.length ? (totalParticipants.value / courses.value.length).toFixed(1) : '0',
)
const maxParticipants = computed(() =>
  Math.max(1, ...courses.value.map((course) => course.enrollment_count)),
)
const orderedCourses = computed(() =>
  [...courses.value].sort((a, b) => b.enrollment_count - a.enrollment_count),
)

function formatDate(value: string | null) {
  if (!value) return 'Не указана'
  return new Date(`${value}T00:00:00`).toLocaleDateString('ru-RU')
}

const statLabels: Record<string, string> = {
  users: 'Всего пользователей',
  admins: 'Администраторы',
  teachers: 'Учителя',
  students: 'Студенты',
  blocked_users: 'Заблокированные пользователи',
  courses: 'Всего курсов',
  blocked_courses: 'Заблокированные курсы',
  grades: 'Оценки',
  average_participants: 'Среднее участников',
}

async function load() {
  error.value = ''
  try {
    const [statsResponse, usersResponse, coursesResponse, gradesResponse] = await Promise.all([
      http.get('/admin/stats/'),
      http.get('/admin/users/'),
      http.get('/admin/courses/'),
      http.get('/admin/grades/'),
    ])
    stats.value = statsResponse.data
    users.value = usersResponse.data
    courses.value = coursesResponse.data
    grades.value = gradesResponse.data
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить данные панели.'
  }
}

async function addTeacher() {
  error.value = ''
  try {
    await http.post('/admin/users/', { ...teacher, role: 'teacher' })
    Object.assign(teacher, { username: '', email: '', password: '', first_name: '', last_name: '' })
    await load()
    alerts.success('Учитель добавлен.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось добавить учителя.'
    error.value = message
    alerts.error(message)
  }
}

async function updateUser(user: AdminUser, changes: Partial<AdminUser>) {
  await http.patch(`/admin/users/${user.id}/`, changes)
  await load()
  alerts.success('Пользователь изменён.')
}

async function deleteUser(user: AdminUser) {
  if (!window.confirm(`Удалить пользователя ${user.username}?`)) return
  await http.delete(`/admin/users/${user.id}/`)
  await load()
  alerts.success('Пользователь удалён.')
}

async function toggleCourse(course: AdminCourse) {
  await http.patch(`/admin/courses/${course.id}/`, { is_blocked: !course.is_blocked })
  await load()
  alerts.success(course.is_blocked ? 'Курс разблокирован.' : 'Курс заблокирован.')
}

async function deleteCourse(course: AdminCourse) {
  if (!window.confirm(`Удалить курс «${course.title}»?`)) return
  try {
    await http.delete(`/admin/courses/${course.id}/`)
    await load()
    alerts.success('Курс удалён.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось удалить курс.'
    error.value = message
    alerts.error(message)
  }
}

async function updateGrade(grade: AdminGrade) {
  await http.patch(`/admin/grades/${grade.id}/`, {
    score: grade.score,
    feedback: grade.feedback,
  })
  await load()
  alerts.success('Оценка изменена.')
}

onMounted(() => {
  void load()
  expirationTimer = setInterval(() => void load(), 60_000)
})

onBeforeUnmount(() => {
  if (expirationTimer) clearInterval(expirationTimer)
})
</script>

<template>
  <DefaultLayout>
    <section class="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div class="border-b border-slate-200 px-4 py-5 sm:px-6">
        <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Супер-администратор</p>
        <h1 class="mt-1 text-3xl font-bold">Панель управления</h1>
      </div>

      <nav class="flex flex-wrap gap-2 border-b border-slate-200 px-4 py-3 sm:px-6">
        <button v-for="item in (['stats', 'users', 'courses', 'grades'] as Tab[])" :key="item"
          class="rounded-lg px-3 py-2 text-sm font-medium"
          :class="tab === item ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'"
          type="button" @click="tab = item">
          {{ item === 'stats' ? 'Статистика' : item === 'users' ? 'Пользователи' : item === 'courses' ? 'Курсы' : 'Оценки' }}
        </button>
      </nav>

      <p v-if="error" class="mx-4 mt-5 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 sm:mx-6">{{ error }}</p>

      <div v-if="tab === 'stats'" class="p-4 sm:p-6">
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <article v-for="(value, key) in stats" :key="key" class="rounded-xl border border-slate-200 p-5">
            <p class="text-sm text-slate-500">{{ statLabels[key] || key }}</p>
            <p class="mt-2 text-3xl font-bold">{{ key === 'average_participants' ? averageParticipants : value }}</p>
          </article>
          <article class="rounded-xl border border-indigo-100 bg-indigo-50 p-5">
            <p class="text-sm text-indigo-700">Всего участников</p>
            <p class="mt-2 text-3xl font-bold text-indigo-950">{{ totalParticipants }}</p>
          </article>
        </div>

        <section class="mt-6 rounded-xl border border-slate-200 p-4 sm:p-5">
          <div class="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p class="text-sm font-semibold text-indigo-600">Анализ участников</p>
              <h2 class="mt-1 text-xl font-bold">Количество участников по курсам</h2>
            </div>
            <p class="text-sm text-slate-500">Среднее: <span class="font-bold text-slate-900">{{ averageParticipants }}</span></p>
          </div>

          <div v-if="orderedCourses.length" class="mt-5 space-y-4">
            <div v-for="course in orderedCourses" :key="course.id">
              <div class="mb-1 flex items-center justify-between gap-3 text-sm">
                <span class="max-w-[70%] truncate font-medium">{{ course.title }}</span>
                <span class="shrink-0 text-slate-500">{{ course.enrollment_count }} уч.</span>
              </div>
              <div class="h-3 overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-indigo-500 transition-all"
                  :style="{ width: `${Math.max(2, (course.enrollment_count / maxParticipants) * 100)}%` }"
                />
              </div>
            </div>
          </div>
          <p v-else class="mt-5 text-sm text-slate-500">Курсов пока нет.</p>
        </section>

        <section class="mt-6">
          <div class="mb-3">
            <p class="text-sm font-semibold text-indigo-600">Полный список</p>
            <h2 class="mt-1 text-xl font-bold">Все курсы</h2>
          </div>
          <div v-if="courses.length" class="overflow-x-auto rounded-xl border border-slate-200">
            <table class="w-full text-left text-sm">
              <thead class="border-b bg-slate-50 text-slate-500">
                <tr><th class="px-4 py-3">Курс</th><th>Учитель</th><th>Участники</th><th>Дата начала</th><th>Дата окончания</th><th>Статус</th></tr>
              </thead>
              <tbody>
                <tr v-for="course in courses" :key="course.id" class="border-b last:border-0">
                  <td class="px-4 py-3 font-medium">{{ course.title }}</td>
                  <td>{{ course.teacher.username }}</td>
                  <td>{{ course.enrollment_count }}</td>
                  <td>{{ formatDate(course.start_date) }}</td>
                  <td>{{ formatDate(course.end_date) }}</td>
                  <td>
                    <span class="rounded-full px-2 py-1 text-xs" :class="course.is_blocked ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-700'">
                      {{ course.is_blocked ? 'Заблокирован' : 'Активен' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="rounded-xl border border-slate-200 p-5 text-sm text-slate-500">Курсов пока нет.</p>
        </section>
      </div>

      <div v-if="tab === 'users'" class="p-4 sm:p-6">
        <form class="mb-6 grid gap-3 rounded-xl bg-slate-50 p-4 md:grid-cols-5" @submit.prevent="addTeacher">
          <input v-model="teacher.username" class="rounded-lg border border-slate-300 px-3 py-2" placeholder="Логин учителя" required />
          <input v-model="teacher.email" type="email" class="rounded-lg border border-slate-300 px-3 py-2" placeholder="Email" />
          <input v-model="teacher.first_name" class="rounded-lg border border-slate-300 px-3 py-2" placeholder="Имя" />
          <input v-model="teacher.password" type="password" class="rounded-lg border border-slate-300 px-3 py-2" placeholder="Пароль" required />
          <button class="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white" type="submit">Добавить учителя</button>
        </form>

        <div class="overflow-x-auto">
          <table class="w-full text-left text-sm">
            <thead class="border-b text-slate-500">
              <tr><th class="py-3">Пользователь</th><th>Роль</th><th>Статус</th><th class="text-right">Действия</th></tr>
            </thead>
            <tbody>
              <tr v-for="user in users" :key="user.id" class="border-b last:border-0">
                <td class="py-3">
                  <p class="font-medium">{{ user.username }}</p>
                  <p class="text-slate-500">{{ user.email }}</p>
                </td>
                <td>
                  <select :value="user.role" class="rounded-lg border border-slate-300 px-2 py-1"
                    @change="updateUser(user, { role: ($event.target as HTMLSelectElement).value as AdminUser['role'] })">
                    <option value="student">student</option>
                    <option value="teacher">teacher</option>
                    <option value="admin">admin</option>
                  </select>
                </td>
                <td>{{ user.is_active ? 'Активен' : 'Заблокирован' }}</td>
                <td class="py-3 text-right">
                  <button class="mr-2 text-indigo-600" type="button" @click="updateUser(user, { is_active: !user.is_active })">
                    {{ user.is_active ? 'Заблокировать' : 'Разблокировать' }}
                  </button>
                  <button class="text-red-600" type="button" @click="deleteUser(user)">Удалить</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="tab === 'courses'" class="overflow-x-auto p-4 sm:p-6">
        <table class="w-full text-left text-sm">
          <thead class="border-b text-slate-500">
            <tr><th class="py-3">Курс</th><th>Учитель</th><th>Ученики</th><th>Статус</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="course in courses" :key="course.id" class="border-b last:border-0">
              <td class="py-3 font-medium">{{ course.title }}</td>
              <td>{{ course.teacher.username }}</td>
              <td>{{ course.enrollment_count }}</td>
              <td>{{ course.is_blocked ? 'Заблокирован' : 'Активен' }}</td>
              <td class="text-right">
                <button class="mr-3 text-indigo-600" type="button" @click="toggleCourse(course)">
                  {{ course.is_blocked ? 'Разблокировать' : 'Заблокировать' }}
                </button>
                <button class="text-red-600" type="button" @click="deleteCourse(course)">
                  Удалить
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="tab === 'grades'" class="overflow-x-auto p-4 sm:p-6">
        <table class="w-full text-left text-sm">
          <thead class="border-b text-slate-500">
            <tr><th class="py-3">Ученик</th><th>Задание</th><th>Баллы</th><th>Комментарий</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="grade in grades" :key="grade.id" class="border-b last:border-0">
              <td class="py-3">{{ grade.student.username }}</td>
              <td>{{ grade.assignment.title }}</td>
              <td><input v-model="grade.score" type="number" min="0" class="w-24 rounded-lg border border-slate-300 px-2 py-1" /></td>
              <td><input v-model="grade.feedback" class="w-full min-w-48 rounded-lg border border-slate-300 px-2 py-1" /></td>
              <td><button class="text-indigo-600" type="button" @click="updateGrade(grade)">Сохранить</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </DefaultLayout>
</template>
