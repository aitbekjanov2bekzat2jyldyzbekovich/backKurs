<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'
import { useAlertStore } from '../stores/alert'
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

interface CoursePlan {
  id: number
  title: string
  description: string
  start_date: string | null
  end_date: string | null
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
  submission?: {
    id: number
    status: 'draft' | 'submitted' | 'graded'
    answer: string
    answers: Record<string, string | string[]>
    file: string | null
    submitted_at: string
    grade: { score: string; feedback: string; graded_at: string } | null
  } | null
}

interface CourseProgress {
  lessons: { completed: number; total: number; percent: number }
  assignments: { graded: number; total: number; percent: number }
  course_percent: number
  final_score: { earned: string; max: string; percent: number }
  history: Array<{
    submission_id: number
    assignment: string
    status: string
    submitted_at: string
    score: string | null
    max_score: number
    feedback: string
  }>
}

const auth = useAuthStore()
const router = useRouter()
const alerts = useAlertStore()
const isTeacher = computed(() => auth.user?.role === 'teacher')
const courses = ref<Course[]>([])
type TeacherSection = 'courses' | 'create' | 'edit' | 'profile'
const teacherSection = ref<TeacherSection>('courses')
const loading = ref(false)
const error = ref('')
const editingId = ref<number | null>(null)
const lessons = ref<Record<number, Lesson[]>>({})
const plans = ref<Record<number, CoursePlan[]>>({})
const schedules = ref<Record<number, ScheduleItem[]>>({})
const assignments = ref<Record<number, Assignment[]>>({})
const courseProgress = ref<Record<number, CourseProgress>>({})
const studentCourses = ref<Course[]>([])
const studentSection = ref<'courses' | 'progress' | 'profile'>('courses')
const isStudent = computed(() => auth.user?.role === 'student')
const studentDisplayName = computed(() => {
  const fullName = [auth.user?.first_name, auth.user?.last_name].filter(Boolean).join(' ')
  return fullName || auth.user?.username || 'Ученик'
})
const studentInitials = computed(() => studentDisplayName.value
  .split(/\s+/)
  .map((part) => part.charAt(0))
  .slice(0, 2)
  .join('')
  .toUpperCase())
const studentProgressSummary = computed(() => {
  const progress = studentCourses.value
    .map((course) => courseProgress.value[course.id])
    .filter((item): item is CourseProgress => Boolean(item))
  const average = (selectValue: (item: CourseProgress) => number) => progress.length
    ? Math.round(progress.reduce((total, item) => total + selectValue(item), 0) / progress.length)
    : 0
  return {
    courseCount: progress.length,
    averageProgress: average((item) => item.course_percent),
    averageScore: average((item) => item.final_score.percent),
  }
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

function resetForm() {
  editingId.value = null
  form.title = ''
  form.description = ''
  form.start_date = ''
  form.end_date = ''
  form.format = 'online'
  form.address = ''
  form.cover = null
  error.value = ''
}

async function loadCourses() {
  if (!isTeacher.value) return
  loading.value = true
  try {
    const { data } = await http.get('/teacher/courses/')
    courses.value = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить курсы.'
  } finally {
    loading.value = false
  }
}

function onCoverChange(event: Event) {
  const input = event.target as HTMLInputElement
  form.cover = input.files?.[0] || null
}

function editCourse(course: Course) {
  void router.push(`/courses/${course.id}/edit`)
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

  try {
    const isEditing = editingId.value !== null
    if (isEditing) {
      await http.patch(`/teacher/courses/${editingId.value}/`, payload)
    } else {
      await http.post('/teacher/courses/', payload)
    }
    alerts.success(isEditing ? 'Курс изменён.' : 'Курс создан.')
    resetForm()
    await loadCourses()
  } catch (e: any) {
    const message = e.response?.data?.detail || 'Не удалось сохранить курс.'
    error.value = message
    alerts.error(message)
  }
}

async function loadLessons(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/lessons/`)
    lessons.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить уроки.'
  }
}

async function loadStudentCourses() {
  if (!isStudent.value) return
  try {
    const { data } = await http.get('/student/courses/')
    studentCourses.value = data
    await Promise.all(data.map((course: Course) => Promise.all([
      loadStudentLessons(course.id),
      loadStudentPlanAndSchedule(course.id),
      loadStudentAssignments(course.id),
      loadCourseProgress(course.id),
    ])))
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить курсы.'
  }
}

async function loadStudentLessons(courseId: number) {
  try {
    const { data } = await http.get(`/courses/${courseId}/lessons/`)
    lessons.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить уроки.'
  }
}

async function loadPlans(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/plans/`)
    plans.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить план курса.'
  }
}

async function loadSchedule(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/schedule/`)
    schedules.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить расписание.'
  }
}

async function loadStudentPlanAndSchedule(courseId: number) {
  const [plansResponse, scheduleResponse] = await Promise.all([
    http.get(`/courses/${courseId}/plans/`),
    http.get(`/courses/${courseId}/schedule/`),
  ])
  plans.value[courseId] = plansResponse.data
  schedules.value[courseId] = scheduleResponse.data
}

async function loadStudentAssignments(courseId: number) {
  try {
    const { data } = await http.get(`/courses/${courseId}/assignments/`)
    assignments.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить задания.'
  }
}

async function loadCourseProgress(courseId: number) {
  try {
    const { data } = await http.get(`/courses/${courseId}/progress/`)
    courseProgress.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить успеваемость.'
  }
}

async function loadAssignments(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/assignments/`)
    assignments.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить задания.'
  }
}


onMounted(async () => {
  if (isTeacher.value) {
    await loadCourses()
    await Promise.all(courses.value.map(async (course) => {
      await Promise.all([
        loadLessons(course.id),
        loadPlans(course.id),
        loadSchedule(course.id),
        loadAssignments(course.id),
      ])
    }))
  } else if (isStudent.value) {
    await loadStudentCourses()
  }
})
</script>

<template>
  <DefaultLayout>
    <section v-if="isTeacher" class="mt-8 grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
      <aside class="h-fit rounded-2xl border border-slate-200 bg-white p-3 shadow-sm lg:sticky lg:top-24">
        <button type="button" class="flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
          :class="teacherSection === 'courses' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
          @click="teacherSection = 'courses'">
          Мои курсы
        </button>
        <button type="button" class="mt-1 flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
          :class="teacherSection === 'create' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
          @click="teacherSection = 'create'; resetForm()">
          Создать курс
        </button>
        <button type="button" class="mt-1 flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
          :class="teacherSection === 'edit' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
          @click="teacherSection = 'edit'">
          Редактирование
        </button>
        <button type="button" class="mt-1 flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
          :class="teacherSection === 'profile' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
          @click="teacherSection = 'profile'">
          Профиль
        </button>
      </aside>

      <div>
      <form v-if="teacherSection === 'create'" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6" @submit.prevent="saveCourse">
        <div class="flex items-center justify-between">
          <h2 class="text-xl font-bold">{{ editingId ? 'Редактировать курс' : 'Создать курс' }}</h2>
          <button v-if="editingId" type="button" class="text-sm text-slate-500 hover:text-slate-800" @click="resetForm">
            Отмена
          </button>
        </div>

        <div v-if="error" class="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {{ error }}
        </div>

        <div class="mt-5 grid gap-4 md:grid-cols-2">
          <label class="md:col-span-2">
            <span class="text-sm font-medium">Название</span>
            <input v-model="form.title" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required />
          </label>
          <label class="md:col-span-2">
            <span class="text-sm font-medium">Описание</span>
            <textarea v-model="form.description" rows="4" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2"></textarea>
          </label>
          <label>
            <span class="text-sm font-medium">Дата начала</span>
            <input v-model="form.start_date" type="date" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label>
            <span class="text-sm font-medium">Дата окончания</span>
            <input v-model="form.end_date" type="date" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label>
            <span class="text-sm font-medium">Формат</span>
            <select v-model="form.format" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2">
              <option value="online">Онлайн</option>
              <option value="offline">Офлайн</option>
            </select>
          </label>
          <label v-if="form.format === 'offline'">
            <span class="text-sm font-medium">Адрес проведения</span>
            <input v-model="form.address" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label class="md:col-span-2">
            <span class="text-sm font-medium">Обложка</span>
            <input type="file" accept="image/*" class="mt-2 block w-full text-sm" @change="onCoverChange" />
          </label>
        </div>

        <button type="submit" class="mt-5 rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white hover:bg-indigo-700">
          {{ editingId ? 'Сохранить изменения' : 'Создать курс' }}
        </button>
      </form>

      <div v-if="teacherSection === 'edit'">
        <h2 class="text-xl font-bold">Редактирование курса</h2>
        <p class="mt-2 text-sm text-slate-600">Выберите курс, который хотите изменить.</p>
        <p v-if="loading" class="mt-4 text-slate-500">Загрузка...</p>
        <div v-else class="mt-4 grid gap-4 sm:grid-cols-2">
          <article v-for="course in courses" :key="course.id"
            class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-40 w-full object-cover" />
            <div v-else class="flex h-40 items-center justify-center bg-gradient-to-br from-indigo-500 to-violet-600 text-4xl font-bold text-white">
              {{ course.title.charAt(0).toUpperCase() }}
            </div>
            <div class="p-5">
              <h3 class="text-lg font-bold">{{ course.title }}</h3>
              <p class="mt-2 line-clamp-2 text-sm text-slate-600">{{ course.description || 'Описание не указано' }}</p>
              <button type="button" class="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
                @click="editCourse(course)">
                Редактировать
              </button>
            </div>
          </article>
        </div>
        <p v-if="!loading && courses.length === 0" class="mt-4 text-slate-500">У вас пока нет курсов для редактирования.</p>
      </div>

      <div v-if="teacherSection === 'courses'">
        <h2 class="text-xl font-bold">Мои курсы</h2>
        <p v-if="loading" class="mt-4 text-slate-500">Загрузка...</p>
        <div v-else class="mt-4 grid gap-5 md:grid-cols-2">
          <article v-for="course in courses" :key="course.id"
            class="cursor-pointer overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md"
            @click="router.push(`/teacher/courses/${course.id}`)">
            <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-40 w-full object-cover" />
            <div v-else class="flex h-40 items-center justify-center bg-gradient-to-br from-indigo-500 to-violet-600 text-4xl font-bold text-white">
              {{ course.title.charAt(0).toUpperCase() }}
            </div>
            <div class="p-5">
              <h3 class="text-lg font-bold">{{ course.title }}</h3>
              <p class="mt-2 line-clamp-3 text-sm text-slate-600">{{ course.description || 'Описание не указано' }}</p>
              <p class="mt-3 text-sm text-slate-600">
                {{ course.format === 'online' ? 'Онлайн' : `Офлайн: ${course.address}` }}
              </p>
            </div>
          </article>
        </div>
        <p v-if="!loading && courses.length === 0" class="mt-4 text-slate-500">У вас пока нет курсов.</p>
      </div>
      <article v-if="teacherSection === 'profile'" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
        <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Профиль</p>
        <h2 class="mt-2 text-2xl font-bold">{{ auth.user?.first_name || auth.user?.username }}</h2>
        <dl class="mt-5 grid gap-4 sm:grid-cols-2">
          <div class="rounded-xl bg-slate-50 p-4"><dt class="text-sm text-slate-500">Логин</dt><dd class="mt-1 font-semibold">{{ auth.user?.username }}</dd></div>
          <div class="rounded-xl bg-slate-50 p-4"><dt class="text-sm text-slate-500">Email</dt><dd class="mt-1 font-semibold">{{ auth.user?.email || 'Не указан' }}</dd></div>
          <div class="rounded-xl bg-slate-50 p-4"><dt class="text-sm text-slate-500">Имя</dt><dd class="mt-1 font-semibold">{{ auth.user?.first_name || 'Не указано' }}</dd></div>
          <div class="rounded-xl bg-slate-50 p-4"><dt class="text-sm text-slate-500">Фамилия</dt><dd class="mt-1 font-semibold">{{ auth.user?.last_name || 'Не указана' }}</dd></div>
        </dl>
      </article>
      </div>
    </section>
    <section v-if="isStudent" class="mt-8">
      <div class="grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside class="h-fit rounded-2xl border border-slate-200 bg-white p-3 shadow-sm lg:sticky lg:top-24">
          <div class="mb-3 rounded-xl bg-indigo-50 p-4">
            <div class="flex items-center gap-3">
              <div class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-indigo-600 font-bold text-white">
                {{ studentInitials }}
              </div>
              <div class="min-w-0">
                <p class="truncate font-semibold text-slate-900">{{ studentDisplayName }}</p>
                <p class="truncate text-sm text-slate-500">@{{ auth.user?.username }}</p>
              </div>
            </div>
          </div>
          <button
            type="button"
            class="flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
            :class="studentSection === 'courses' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
            @click="studentSection = 'courses'"
          >
            Мои курсы
          </button>
          <button
            type="button"
            class="mt-1 flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
            :class="studentSection === 'progress' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
            @click="studentSection = 'progress'"
          >
            Успеваемость
          </button>
          <button
            type="button"
            class="mt-1 flex w-full items-center rounded-xl px-4 py-3 text-left font-semibold"
            :class="studentSection === 'profile' ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-slate-100'"
            @click="studentSection = 'profile'"
          >
            Профиль
          </button>
        </aside>

        <div>
          <div v-if="studentSection === 'courses'">
            <h2 class="text-xl font-bold">Курсы</h2>
            <div class="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <button
                v-for="course in studentCourses"
                :key="course.id"
                type="button"
                class="overflow-hidden rounded-2xl border border-slate-200 bg-white text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                @click="router.push(`/courses/${course.id}`)"
              >
                <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-36 w-full object-cover" />
                <div v-else class="flex h-36 items-center justify-center bg-gradient-to-br from-indigo-500 to-violet-600 text-4xl font-bold text-white">
                  {{ course.title.charAt(0).toUpperCase() }}
                </div>
                <div class="p-5">
                  <h3 class="text-lg font-bold">{{ course.title }}</h3>
                  <p class="mt-2 line-clamp-2 text-sm text-slate-600">{{ course.description || 'Описание не указано' }}</p>
                  <p class="mt-3 text-xs font-semibold text-indigo-600">Открыть материалы →</p>
                </div>
              </button>
            </div>
            <p v-if="studentCourses.length === 0" class="mt-4 text-slate-500">У вас пока нет курсов.</p>
          </div>

          <div v-else-if="studentSection === 'progress'">
            <h2 class="text-xl font-bold">Успеваемость</h2>
            <section v-if="studentProgressSummary.courseCount" class="mt-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 class="font-semibold">Общая сводка</h3>
              <div class="mt-4 grid gap-6 sm:grid-cols-2">
                <div class="flex items-center gap-4">
                  <div
                    class="relative h-28 w-28 shrink-0 rounded-full"
                    role="img"
                    :aria-label="`Средний прогресс по курсам: ${studentProgressSummary.averageProgress}%`"
                    :style="{ background: `conic-gradient(#4f46e5 ${studentProgressSummary.averageProgress}%, #e2e8f0 0)` }"
                  >
                    <div class="absolute inset-3 flex items-center justify-center rounded-full bg-white text-xl font-bold text-indigo-700">
                      {{ studentProgressSummary.averageProgress }}%
                    </div>
                  </div>
                  <p class="font-medium">Средний прогресс по курсам</p>
                </div>
                <div class="flex items-center gap-4">
                  <div
                    class="relative h-28 w-28 shrink-0 rounded-full"
                    role="img"
                    :aria-label="`Средний итоговый балл: ${studentProgressSummary.averageScore}%`"
                    :style="{ background: `conic-gradient(#059669 ${studentProgressSummary.averageScore}%, #e2e8f0 0)` }"
                  >
                    <div class="absolute inset-3 flex items-center justify-center rounded-full bg-white text-xl font-bold text-emerald-700">
                      {{ studentProgressSummary.averageScore }}%
                    </div>
                  </div>
                  <p class="font-medium">Средний итоговый балл</p>
                </div>
              </div>
            </section>
            <p v-if="studentCourses.length === 0" class="mt-4 rounded-xl bg-white p-5 text-slate-500">
              Успеваемость появится после записи на курс.
            </p>
            <div class="mt-4 grid gap-4 sm:grid-cols-2">
              <article v-for="course in studentCourses" :key="course.id" class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 class="font-bold">{{ course.title }}</h3>
                <div v-if="courseProgress[course.id]" class="mt-4 grid grid-cols-2 gap-3">
                  <div class="rounded-xl bg-indigo-50 p-3"><p class="text-xs text-slate-500">Прохождение</p><p class="mt-1 text-2xl font-bold text-indigo-700">{{ courseProgress[course.id].course_percent }}%</p></div>
                  <div class="rounded-xl bg-emerald-50 p-3"><p class="text-xs text-slate-500">Итоговый балл</p><p class="mt-1 text-2xl font-bold text-emerald-700">{{ courseProgress[course.id].final_score.percent }}%</p></div>
                  <p class="text-sm text-slate-600">Уроки: {{ courseProgress[course.id].lessons.completed }} / {{ courseProgress[course.id].lessons.total }}</p>
                  <p class="text-sm text-slate-600">Оценено: {{ courseProgress[course.id].assignments.graded }} / {{ courseProgress[course.id].assignments.total }}</p>
                </div>
                <div v-if="courseProgress[course.id]" class="mt-4 space-y-3">
                  <div>
                    <div class="mb-1 flex justify-between text-xs text-slate-600">
                      <span>Прохождение курса</span>
                      <span>{{ courseProgress[course.id].course_percent }}%</span>
                    </div>
                    <div
                      class="h-2 overflow-hidden rounded-full bg-slate-100"
                      role="progressbar"
                      :aria-valuenow="courseProgress[course.id].course_percent"
                      aria-valuemin="0"
                      aria-valuemax="100"
                      :aria-label="`Прохождение курса ${course.title}`"
                    >
                      <div class="h-full rounded-full bg-indigo-600 transition-all" :style="{ width: `${courseProgress[course.id].course_percent}%` }"></div>
                    </div>
                  </div>
                  <div>
                    <div class="mb-1 flex justify-between text-xs text-slate-600">
                      <span>Итоговый балл</span>
                      <span>{{ courseProgress[course.id].final_score.percent }}%</span>
                    </div>
                    <div
                      class="h-2 overflow-hidden rounded-full bg-slate-100"
                      role="progressbar"
                      :aria-valuenow="courseProgress[course.id].final_score.percent"
                      aria-valuemin="0"
                      aria-valuemax="100"
                      :aria-label="`Итоговый балл по курсу ${course.title}`"
                    >
                      <div class="h-full rounded-full bg-emerald-600 transition-all" :style="{ width: `${courseProgress[course.id].final_score.percent}%` }"></div>
                    </div>
                  </div>
                </div>
                <div v-if="courseProgress[course.id]?.history.length" class="mt-4 border-t border-slate-100 pt-3">
                  <p class="text-sm font-semibold">Последние оценки</p>
                  <div v-for="item in courseProgress[course.id].history" :key="item.submission_id" class="mt-2 text-sm">
                    <p class="font-medium">{{ item.assignment }}</p>
                    <p class="text-slate-600">{{ item.status === 'graded' ? 'Проверено' : 'Отправлено' }}<span v-if="item.score !== null"> · {{ item.score }} / {{ item.max_score }}</span></p>
                  </div>
                </div>
              </article>
            </div>
          </div>

          <div v-else>
            <h2 class="text-xl font-bold">Профиль ученика</h2>
            <p class="mt-2 text-sm text-slate-600">Личные данные аккаунта.</p>
            <article class="mt-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
              <div class="flex items-center gap-4 border-b border-slate-100 pb-5">
                <div class="flex h-14 w-14 items-center justify-center rounded-full bg-indigo-600 text-lg font-bold text-white">
                  {{ studentInitials }}
                </div>
                <div>
                  <h3 class="text-lg font-bold">{{ studentDisplayName }}</h3>
                  <p class="text-sm text-slate-500">Ученик</p>
                </div>
              </div>
              <dl class="mt-5 grid gap-4 sm:grid-cols-2">
                <div class="rounded-xl bg-slate-50 p-4">
                  <dt class="text-sm text-slate-500">Логин</dt>
                  <dd class="mt-1 font-semibold">{{ auth.user?.username || 'Не указан' }}</dd>
                </div>
                <div class="rounded-xl bg-slate-50 p-4">
                  <dt class="text-sm text-slate-500">Email</dt>
                  <dd class="mt-1 break-all font-semibold">{{ auth.user?.email || 'Не указан' }}</dd>
                </div>
                <div class="rounded-xl bg-slate-50 p-4">
                  <dt class="text-sm text-slate-500">Имя</dt>
                  <dd class="mt-1 font-semibold">{{ auth.user?.first_name || 'Не указано' }}</dd>
                </div>
                <div class="rounded-xl bg-slate-50 p-4">
                  <dt class="text-sm text-slate-500">Фамилия</dt>
                  <dd class="mt-1 font-semibold">{{ auth.user?.last_name || 'Не указана' }}</dd>
                </div>
              </dl>
            </article>
          </div>
        </div>
      </div>
    </section>
  </DefaultLayout>
</template>
