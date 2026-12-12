<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import http from '../api/http'
import DefaultLayout from '../layouts/DefaultLayout.vue'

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
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось добавить учителя.'
  }
}

async function updateUser(user: AdminUser, changes: Partial<AdminUser>) {
  await http.patch(`/admin/users/${user.id}/`, changes)
  await load()
}

async function deleteUser(user: AdminUser) {
  if (!window.confirm(`Удалить пользователя ${user.username}?`)) return
  await http.delete(`/admin/users/${user.id}/`)
  await load()
}

async function toggleCourse(course: AdminCourse) {
  await http.patch(`/admin/courses/${course.id}/`, { is_blocked: !course.is_blocked })
  await load()
}

async function updateGrade(grade: AdminGrade) {
  await http.patch(`/admin/grades/${grade.id}/`, {
    score: grade.score,
    feedback: grade.feedback,
  })
  await load()
}

onMounted(load)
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

      <div v-if="tab === 'stats'" class="grid gap-4 p-4 sm:grid-cols-2 sm:p-6 lg:grid-cols-4">
        <article v-for="(value, key) in stats" :key="key" class="rounded-xl border border-slate-200 p-5">
          <p class="text-sm text-slate-500">{{ key }}</p>
          <p class="mt-2 text-3xl font-bold">{{ value }}</p>
        </article>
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
                <button class="text-indigo-600" type="button" @click="toggleCourse(course)">
                  {{ course.is_blocked ? 'Разблокировать' : 'Заблокировать' }}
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
