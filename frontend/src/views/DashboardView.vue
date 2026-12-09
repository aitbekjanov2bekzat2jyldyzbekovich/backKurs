<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'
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

interface CourseInvite {
  code: string
  url: string
  is_active: boolean
  expires_at: string | null
  max_uses: number | null
  uses: number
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

interface CourseSubmission {
  id: number
  status: 'draft' | 'submitted' | 'graded'
  answer: string
  answers: Record<string, string | string[]>
  file: string | null
  submitted_at: string
  student: { id: number; username: string }
  assignment: { id: number; title: string; is_test: boolean; max_score: number }
  grade: { score: string; feedback: string; graded_at: string } | null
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
const isTeacher = computed(() => auth.user?.role === 'teacher')
const courses = ref<Course[]>([])
const loading = ref(false)
const error = ref('')
const editingId = ref<number | null>(null)
const invites = ref<Record<number, CourseInvite[]>>({})
const inviteExpires = ref<Record<number, string>>({})
const inviteMaxUses = ref<Record<number, string>>({})
const lessons = ref<Record<number, Lesson[]>>({})
const lessonForm = reactive<Record<number, { title: string; content: string; order: string; pdf: File | null }>>({})
const plans = ref<Record<number, CoursePlan[]>>({})
const schedules = ref<Record<number, ScheduleItem[]>>({})
const planForm = reactive<Record<number, { title: string; description: string; start_date: string; end_date: string; order: string }>>({})
const scheduleForm = reactive<Record<number, { title: string; date: string; start_time: string; end_time: string; location: string; online_link: string; lesson: string }>>({})
const assignments = ref<Record<number, Assignment[]>>({})
const assignmentForm = reactive<Record<number, { title: string; description: string; is_test: boolean; due_date: string; max_score: string; lesson: string }>>({})
const questionForms = reactive<Record<number, { text: string; question_type: 'text' | 'single' | 'multiple'; choices: string; correct_answer: string; points: string; order: string }>>({})
const studentAnswers = reactive<Record<number, Record<number, string | string[]>>>({})
const studentTextAnswers = reactive<Record<number, string>>({})
const studentFiles = reactive<Record<number, File | null>>({})
const teacherSubmissions = ref<Record<number, CourseSubmission[]>>({})
const gradeForms = reactive<Record<number, { score: string; feedback: string }>>({})
const courseProgress = ref<Record<number, CourseProgress>>({})
const studentCourses = ref<Course[]>([])
const isStudent = computed(() => auth.user?.role === 'student')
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
  editingId.value = course.id
  form.title = course.title
  form.description = course.description
  form.start_date = course.start_date || ''
  form.end_date = course.end_date || ''
  form.format = course.format
  form.address = course.address
  form.cover = null
  error.value = ''
  window.scrollTo({ top: 0, behavior: 'smooth' })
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
    if (editingId.value) {
      await http.patch(`/teacher/courses/${editingId.value}/`, payload)
    } else {
      await http.post('/teacher/courses/', payload)
    }
    resetForm()
    await loadCourses()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось сохранить курс.'
  }
}

async function deleteCourse(course: Course) {
  if (!window.confirm(`Удалить курс «${course.title}»?`)) return
  try {
    await http.delete(`/teacher/courses/${course.id}/`)
    await loadCourses()
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось удалить курс.'
  }
}

async function loadInvites(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/invites/`)
    invites.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить приглашения.'
  }
}

async function createInvite(courseId: number) {
  try {
    const expiresAt = inviteExpires.value[courseId]
    const maxUses = inviteMaxUses.value[courseId]
    const { data } = await http.post(`/teacher/courses/${courseId}/invites/`, {
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      max_uses: maxUses || null,
    })
    invites.value[courseId] = [data, ...(invites.value[courseId] || [])]
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось создать приглашение.'
  }
}

async function copyInvite(invite: CourseInvite) {
  const url = `${window.location.origin}/invite/${invite.code}`
  await navigator.clipboard.writeText(url)
}

async function toggleInvite(courseId: number, invite: CourseInvite) {
  await http.patch(`/teacher/courses/${courseId}/invites/${invite.code}/`, {
    is_active: !invite.is_active,
  })
  await loadInvites(courseId)
}

function getLessonForm(courseId: number) {
  if (!lessonForm[courseId]) {
    lessonForm[courseId] = { title: '', content: '', order: '', pdf: null }
  }
  return lessonForm[courseId]
}

function onLessonPdfChange(courseId: number, event: Event) {
  const input = event.target as HTMLInputElement
  getLessonForm(courseId).pdf = input.files?.[0] || null
}

async function loadLessons(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/lessons/`)
    lessons.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить уроки.'
  }
}

async function createLesson(courseId: number) {
  const formData = getLessonForm(courseId)
  if (!formData.title.trim()) {
    error.value = 'Укажите название урока.'
    return
  }
  const payload = new FormData()
  payload.append('title', formData.title)
  payload.append('content', formData.content)
  if (formData.order) payload.append('order', formData.order)
  if (formData.pdf) payload.append('pdf', formData.pdf)
  try {
    await http.post(`/teacher/courses/${courseId}/lessons/`, payload)
    lessonForm[courseId] = { title: '', content: '', order: '', pdf: null }
    await loadLessons(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось добавить урок.'
  }
}

async function deleteLesson(courseId: number, lesson: Lesson) {
  if (!window.confirm(`Удалить урок «${lesson.title}» и его материал?`)) return
  try {
    await http.delete(`/teacher/lessons/${lesson.id}/`)
    await loadLessons(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось удалить урок.'
  }
}

async function removeLessonPdf(courseId: number, lesson: Lesson) {
  try {
    const payload = new FormData()
    payload.append('remove_pdf', 'true')
    await http.patch(`/teacher/lessons/${lesson.id}/`, payload)
    await loadLessons(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось удалить PDF.'
  }
}

async function editLesson(courseId: number, lesson: Lesson) {
  const title = window.prompt('Название урока', lesson.title)
  if (title === null) return
  const content = window.prompt('Текст или описание урока', lesson.content)
  if (content === null) return
  const order = window.prompt('Порядок урока', String(lesson.order))
  if (order === null) return
  try {
    await http.patch(`/teacher/lessons/${lesson.id}/`, {
      title,
      content,
      order,
    })
    await loadLessons(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось изменить урок.'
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

async function completeLesson(courseId: number, lesson: Lesson) {
  try {
    await http.post(`/lessons/${lesson.id}/complete/`)
    await loadStudentLessons(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось отметить урок.'
  }
}

function getPlanForm(courseId: number) {
  if (!planForm[courseId]) {
    planForm[courseId] = { title: '', description: '', start_date: '', end_date: '', order: '' }
  }
  return planForm[courseId]
}

function getScheduleForm(courseId: number) {
  if (!scheduleForm[courseId]) {
    scheduleForm[courseId] = { title: '', date: '', start_time: '', end_time: '', location: '', online_link: '', lesson: '' }
  }
  return scheduleForm[courseId]
}

async function loadPlans(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/plans/`)
    plans.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить план курса.'
  }
}

async function createPlan(courseId: number) {
  const formData = getPlanForm(courseId)
  try {
    await http.post(`/teacher/courses/${courseId}/plans/`, formData)
    planForm[courseId] = { title: '', description: '', start_date: '', end_date: '', order: '' }
    await loadPlans(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось добавить тему.'
  }
}

async function deletePlan(courseId: number, plan: CoursePlan) {
  if (!window.confirm(`Удалить тему «${plan.title}»?`)) return
  await http.delete(`/teacher/courses/${courseId}/plans/${plan.id}/`)
  await loadPlans(courseId)
}

async function loadSchedule(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/schedule/`)
    schedules.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить расписание.'
  }
}

async function createSchedule(courseId: number) {
  const formData = getScheduleForm(courseId)
  try {
    await http.post(`/teacher/courses/${courseId}/schedule/`, formData)
    scheduleForm[courseId] = { title: '', date: '', start_time: '', end_time: '', location: '', online_link: '', lesson: '' }
    await loadSchedule(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось добавить занятие.'
  }
}

async function deleteSchedule(courseId: number, item: ScheduleItem) {
  if (!window.confirm(`Удалить занятие «${item.title}»?`)) return
  await http.delete(`/teacher/courses/${courseId}/schedule/${item.id}/`)
  await loadSchedule(courseId)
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

async function loadTeacherSubmissions(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/submissions/`)
    teacherSubmissions.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить сдачи.'
  }
}

function getGradeForm(submission: CourseSubmission) {
  if (!gradeForms[submission.id]) {
    gradeForms[submission.id] = {
      score: submission.grade?.score || '',
      feedback: submission.grade?.feedback || '',
    }
  }
  return gradeForms[submission.id]
}

async function gradeSubmission(courseId: number, submission: CourseSubmission) {
  const form = gradeForms[submission.id] || {
    score: submission.grade?.score || '',
    feedback: submission.grade?.feedback || '',
  }
  try {
    await http.patch(`/teacher/submissions/${submission.id}/grade/`, form)
    await loadTeacherSubmissions(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось сохранить оценку.'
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

function setTextAnswer(assignmentId: number, value: string) {
  studentTextAnswers[assignmentId] = value
}

function setQuestionAnswer(assignmentId: number, questionId: number, value: string) {
  if (!studentAnswers[assignmentId]) studentAnswers[assignmentId] = {}
  studentAnswers[assignmentId][questionId] = value
}

function toggleMultipleAnswer(assignmentId: number, questionId: number, value: string, event: Event) {
  if (!studentAnswers[assignmentId]) studentAnswers[assignmentId] = {}
  const current = Array.isArray(studentAnswers[assignmentId][questionId])
    ? studentAnswers[assignmentId][questionId] as string[]
    : []
  const checked = (event.target as HTMLInputElement).checked
  studentAnswers[assignmentId][questionId] = checked
    ? [...current, value]
    : current.filter((item) => item !== value)
}

function onSubmissionFile(assignmentId: number, event: Event) {
  const input = event.target as HTMLInputElement
  studentFiles[assignmentId] = input.files?.[0] || null
}

async function submitAssignment(courseId: number, assignment: Assignment) {
  const payload = new FormData()
  payload.append('answer', studentTextAnswers[assignment.id] || '')
  payload.append('answers', JSON.stringify(studentAnswers[assignment.id] || {}))
  if (studentFiles[assignment.id]) payload.append('file', studentFiles[assignment.id] as File)
  try {
    await http.post(
      `/courses/${courseId}/assignments/${assignment.id}/submit/`,
      payload,
    )
    await loadStudentAssignments(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось отправить ответ.'
  }
}

function getAssignmentForm(courseId: number) {
  if (!assignmentForm[courseId]) {
    assignmentForm[courseId] = { title: '', description: '', is_test: false, due_date: '', max_score: '100', lesson: '' }
  }
  return assignmentForm[courseId]
}

function getQuestionForm(assignmentId: number) {
  if (!questionForms[assignmentId]) {
    questionForms[assignmentId] = { text: '', question_type: 'text', choices: '', correct_answer: '', points: '1', order: '' }
  }
  return questionForms[assignmentId]
}

async function loadAssignments(courseId: number) {
  try {
    const { data } = await http.get(`/teacher/courses/${courseId}/assignments/`)
    assignments.value[courseId] = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить задания.'
  }
}

async function createAssignment(courseId: number) {
  const formData = getAssignmentForm(courseId)
  try {
    await http.post(`/teacher/courses/${courseId}/assignments/`, {
      ...formData,
      due_date: formData.due_date ? new Date(formData.due_date).toISOString() : null,
    })
    assignmentForm[courseId] = { title: '', description: '', is_test: false, due_date: '', max_score: '100', lesson: '' }
    await loadAssignments(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось создать задание.'
  }
}

async function deleteAssignment(courseId: number, assignment: Assignment) {
  if (!window.confirm(`Удалить «${assignment.title}»?`)) return
  await http.delete(`/teacher/courses/${courseId}/assignments/${assignment.id}/`)
  await loadAssignments(courseId)
}

async function createQuestion(courseId: number, assignment: Assignment) {
  const formData = getQuestionForm(assignment.id)
  try {
    const choices = formData.choices
      .split('\n')
      .map((item) => item.trim())
      .filter(Boolean)
    await http.post(
      `/teacher/courses/${courseId}/assignments/${assignment.id}/questions/`,
      {
        ...formData,
        choices,
        correct_answer: formData.correct_answer,
      },
    )
    questionForms[assignment.id] = { text: '', question_type: 'text', choices: '', correct_answer: '', points: '1', order: '' }
    await loadAssignments(courseId)
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось добавить вопрос.'
  }
}

async function deleteQuestion(courseId: number, assignment: Assignment, question: AssignmentQuestion) {
  await http.delete(
    `/teacher/courses/${courseId}/assignments/${assignment.id}/questions/${question.id}/`,
  )
  await loadAssignments(courseId)
}

onMounted(async () => {
  if (isTeacher.value) {
    await loadCourses()
    await Promise.all(courses.value.map(async (course) => {
      await Promise.all([
        loadInvites(course.id),
        loadLessons(course.id),
        loadPlans(course.id),
        loadSchedule(course.id),
        loadAssignments(course.id),
        loadTeacherSubmissions(course.id),
      ])
    }))
  } else if (isStudent.value) {
    await loadStudentCourses()
  }
})
</script>

<template>
  <DefaultLayout>
    <section class="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Личный кабинет</p>
      <h1 class="mt-2 text-3xl font-bold">{{ auth.user?.first_name || auth.user?.username }}</h1>
      <p class="mt-3 text-slate-600">Роль: {{ auth.user?.role }}</p>
    </section>

    <section v-if="isTeacher" class="mt-8 space-y-8">
      <form class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" @submit.prevent="saveCourse">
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

      <div>
        <h2 class="text-xl font-bold">Мои курсы</h2>
        <p v-if="loading" class="mt-4 text-slate-500">Загрузка...</p>
        <div v-else class="mt-4 grid gap-5 md:grid-cols-2">
          <article v-for="course in courses" :key="course.id" class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <img v-if="course.cover" :src="course.cover" :alt="course.title" class="h-40 w-full object-cover" />
            <div class="p-5">
              <div class="flex items-start justify-between gap-3">
                <h3 class="text-lg font-bold">{{ course.title }}</h3>
                <span v-if="course.is_blocked" class="rounded-full bg-red-100 px-2 py-1 text-xs font-semibold text-red-700">Заблокирован</span>
              </div>
              <p class="mt-2 line-clamp-3 text-sm text-slate-600">{{ course.description || 'Описание не указано' }}</p>
              <p class="mt-3 text-sm text-slate-600">
                {{ course.format === 'online' ? 'Онлайн' : `Офлайн: ${course.address}` }}
              </p>
              <p v-if="course.start_date || course.end_date" class="mt-1 text-sm text-slate-500">
                {{ course.start_date || '...' }} — {{ course.end_date || '...' }}
              </p>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">Приглашения</p>
                <div class="mt-3 grid gap-2 sm:grid-cols-2">
                  <input v-model="inviteExpires[course.id]" type="datetime-local" class="rounded-lg border border-slate-300 px-2 py-1.5 text-sm" />
                  <input v-model="inviteMaxUses[course.id]" type="number" min="1" placeholder="Лимит использований" class="rounded-lg border border-slate-300 px-2 py-1.5 text-sm" />
                </div>
                <button type="button" class="mt-3 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white" @click="createInvite(course.id)">
                  Создать приглашение
                </button>
                <div v-for="invite in invites[course.id] || []" :key="invite.code" class="mt-3 rounded-lg bg-slate-50 p-3 text-xs">
                  <p class="break-all">/invite/{{ invite.code }}</p>
                  <p class="mt-1 text-slate-500">
                    Использовано: {{ invite.uses }}{{ invite.max_uses ? ` / ${invite.max_uses}` : '' }}
                    <span v-if="invite.expires_at"> · до {{ new Date(invite.expires_at).toLocaleString() }}</span>
                  </p>
                  <div class="mt-2 flex gap-2">
                    <button type="button" class="text-indigo-600" @click="copyInvite(invite)">Копировать</button>
                    <button type="button" class="text-slate-600" @click="toggleInvite(course.id, invite)">
                      {{ invite.is_active ? 'Деактивировать' : 'Активировать' }}
                    </button>
                  </div>
                </div>
              </div>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">Уроки</p>
                <div class="mt-3 grid gap-2">
                  <input v-model="getLessonForm(course.id).title" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Название урока" />
                  <textarea v-model="getLessonForm(course.id).content" rows="2" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Материал или текст урока"></textarea>
                  <div class="grid gap-2 sm:grid-cols-2">
                    <input v-model="getLessonForm(course.id).order" type="number" min="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Порядок" />
                    <input type="file" accept="application/pdf" class="text-sm" @change="onLessonPdfChange(course.id, $event)" />
                  </div>
                  <button type="button" class="w-fit rounded-lg border border-indigo-300 px-3 py-2 text-sm font-semibold text-indigo-700" @click="createLesson(course.id)">
                    Добавить урок
                  </button>
                </div>
                <div v-for="lesson in lessons[course.id] || []" :key="lesson.id" class="mt-3 rounded-lg bg-slate-50 p-3">
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="font-semibold">{{ lesson.order }}. {{ lesson.title }}</p>
                      <p v-if="lesson.content" class="mt-1 text-sm text-slate-600">{{ lesson.content }}</p>
                    </div>
                  </div>
                  <a v-if="lesson.pdf" :href="lesson.pdf" target="_blank" rel="noopener" class="mt-2 inline-block text-sm text-indigo-600 underline">
                    Открыть PDF
                  </a>
                  <div class="mt-2 flex gap-3 text-sm">
                    <button v-if="lesson.pdf" type="button" class="text-red-600" @click="removeLessonPdf(course.id, lesson)">Удалить PDF</button>
                    <button type="button" class="text-indigo-600" @click="editLesson(course.id, lesson)">Редактировать</button>
                    <button type="button" class="text-red-600" @click="deleteLesson(course.id, lesson)">Удалить урок</button>
                  </div>
                </div>
              </div>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">План курса</p>
                <div class="mt-3 grid gap-2">
                  <input v-model="getPlanForm(course.id).title" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Название темы" />
                  <textarea v-model="getPlanForm(course.id).description" rows="2" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Описание темы"></textarea>
                  <div class="grid gap-2 sm:grid-cols-3">
                    <input v-model="getPlanForm(course.id).start_date" type="date" class="rounded-lg border border-slate-300 px-2 py-2 text-sm" />
                    <input v-model="getPlanForm(course.id).end_date" type="date" class="rounded-lg border border-slate-300 px-2 py-2 text-sm" />
                    <input v-model="getPlanForm(course.id).order" type="number" min="1" class="rounded-lg border border-slate-300 px-2 py-2 text-sm" placeholder="Порядок" />
                  </div>
                  <button type="button" class="w-fit rounded-lg border border-indigo-300 px-3 py-2 text-sm font-semibold text-indigo-700" @click="createPlan(course.id)">Добавить тему</button>
                </div>
                <div v-for="plan in plans[course.id] || []" :key="plan.id" class="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
                  <p class="font-semibold">{{ plan.order }}. {{ plan.title }}</p>
                  <p v-if="plan.description" class="mt-1 text-slate-600">{{ plan.description }}</p>
                  <p v-if="plan.start_date || plan.end_date" class="mt-1 text-xs text-slate-500">{{ plan.start_date || '...' }} — {{ plan.end_date || '...' }}</p>
                  <button type="button" class="mt-2 text-xs text-red-600" @click="deletePlan(course.id, plan)">Удалить тему</button>
                </div>
              </div>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">Расписание</p>
                <div class="mt-3 grid gap-2 sm:grid-cols-2">
                  <input v-model="getScheduleForm(course.id).title" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Название занятия" />
                  <input v-model="getScheduleForm(course.id).date" type="date" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                  <input v-model="getScheduleForm(course.id).start_time" type="time" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                  <input v-model="getScheduleForm(course.id).end_time" type="time" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                  <input v-model="getScheduleForm(course.id).location" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Адрес проведения" />
                  <input v-model="getScheduleForm(course.id).online_link" type="url" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Онлайн-ссылка" />
                  <select v-model="getScheduleForm(course.id).lesson" class="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2">
                    <option value="">Урок не привязан</option>
                    <option v-for="lesson in lessons[course.id] || []" :key="lesson.id" :value="String(lesson.id)">
                      {{ lesson.order }}. {{ lesson.title }}
                    </option>
                  </select>
                  <button type="button" class="w-fit rounded-lg border border-indigo-300 px-3 py-2 text-sm font-semibold text-indigo-700" @click="createSchedule(course.id)">Добавить занятие</button>
                </div>
                <div v-for="item in schedules[course.id] || []" :key="item.id" class="mt-3 rounded-lg bg-slate-50 p-3 text-sm">
                  <p class="font-semibold">{{ item.title }}</p>
                  <p class="mt-1 text-slate-600">{{ item.date }} · {{ item.start_time }}–{{ item.end_time }}</p>
                  <p v-if="item.location" class="text-slate-600">Адрес: {{ item.location }}</p>
                  <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="text-indigo-600 underline">Перейти на занятие</a>
                  <button type="button" class="mt-2 block text-xs text-red-600" @click="deleteSchedule(course.id, item)">Удалить занятие</button>
                </div>
              </div>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">Задания и тесты</p>
                <div class="mt-3 grid gap-2 sm:grid-cols-2">
                  <input v-model="getAssignmentForm(course.id).title" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Название задания или теста" />
                  <input v-model="getAssignmentForm(course.id).max_score" type="number" min="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Максимальный балл" />
                  <textarea v-model="getAssignmentForm(course.id).description" rows="2" class="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2" placeholder="Описание"></textarea>
                  <input v-model="getAssignmentForm(course.id).due_date" type="datetime-local" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                  <select v-model="getAssignmentForm(course.id).lesson" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    <option value="">Не привязано к уроку</option>
                    <option v-for="lesson in lessons[course.id] || []" :key="lesson.id" :value="String(lesson.id)">
                      {{ lesson.order }}. {{ lesson.title }}
                    </option>
                  </select>
                  <label class="flex items-center gap-2 text-sm sm:col-span-2">
                    <input v-model="getAssignmentForm(course.id).is_test" type="checkbox" />
                    Это тест
                  </label>
                  <button type="button" class="w-fit rounded-lg border border-indigo-300 px-3 py-2 text-sm font-semibold text-indigo-700" @click="createAssignment(course.id)">Создать</button>
                </div>
                <div v-for="assignment in assignments[course.id] || []" :key="assignment.id" class="mt-4 rounded-lg bg-slate-50 p-3">
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="font-semibold">{{ assignment.is_test ? 'Тест' : 'Задание' }}: {{ assignment.title }}</p>
                      <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
                      <p class="mt-1 text-xs text-slate-500">
                        Макс. балл: {{ assignment.max_score }}
                        <span v-if="assignment.due_date"> · срок: {{ new Date(assignment.due_date).toLocaleString() }}</span>
                      </p>
                    </div>
                    <button type="button" class="text-xs text-red-600" @click="deleteAssignment(course.id, assignment)">Удалить</button>
                  </div>
                  <div v-if="assignment.is_test" class="mt-3 border-t border-slate-200 pt-3">
                    <p class="text-sm font-semibold">Вопросы</p>
                    <div v-for="question in assignment.questions" :key="question.id" class="mt-2 flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-white p-2 text-sm">
                      <div>
                        <p>{{ question.order }}. {{ question.text }} <span class="text-slate-500">({{ question.points }} балл.)</span></p>
                        <p v-if="question.choices.length" class="mt-1 text-xs text-slate-500">{{ question.choices.join(' · ') }}</p>
                      </div>
                      <button type="button" class="text-xs text-red-600" @click="deleteQuestion(course.id, assignment, question)">Удалить</button>
                    </div>
                    <div class="mt-3 grid gap-2">
                      <input v-model="getQuestionForm(assignment.id).text" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Текст вопроса" />
                      <select v-model="getQuestionForm(assignment.id).question_type" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
                        <option value="text">Текстовый ответ</option>
                        <option value="single">Один вариант</option>
                        <option value="multiple">Несколько вариантов</option>
                      </select>
                      <textarea v-if="getQuestionForm(assignment.id).question_type !== 'text'" v-model="getQuestionForm(assignment.id).choices" rows="3" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Варианты ответов: каждый с новой строки"></textarea>
                      <input v-model="getQuestionForm(assignment.id).correct_answer" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Правильный ответ" />
                      <div class="grid gap-2 sm:grid-cols-2">
                        <input v-model="getQuestionForm(assignment.id).points" type="number" min="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Баллы" />
                        <input v-model="getQuestionForm(assignment.id).order" type="number" min="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Порядок" />
                      </div>
                      <button type="button" class="w-fit rounded-lg border border-indigo-300 px-3 py-2 text-sm font-semibold text-indigo-700" @click="createQuestion(course.id, assignment)">Добавить вопрос</button>
                    </div>
                  </div>
                </div>
              </div>
              <div class="mt-4 rounded-lg border border-slate-200 p-3">
                <p class="text-sm font-semibold">Сдачи учеников</p>
                <div v-for="submission in teacherSubmissions[course.id] || []" :key="submission.id" class="mt-3 rounded-lg bg-slate-50 p-3">
                  <p class="font-medium">{{ submission.assignment.title }} — {{ submission.student.username }}</p>
                  <p class="mt-1 text-xs text-slate-500">
                    Статус: {{ submission.status === 'graded' ? 'Проверено' : 'На проверке' }}
                    · отправлено {{ new Date(submission.submitted_at).toLocaleString() }}
                  </p>
                  <p v-if="submission.answer" class="mt-2 text-sm text-slate-700">Ответ: {{ submission.answer }}</p>
                  <a v-if="submission.file" :href="submission.file" target="_blank" rel="noopener" class="mt-2 inline-block text-sm text-indigo-600 underline">Открыть файл</a>
                  <div class="mt-3 grid gap-2 sm:grid-cols-[120px_1fr]">
                    <input v-model="getGradeForm(submission).score" type="number" min="0" :max="submission.assignment.max_score" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Баллы" />
                    <input v-model="getGradeForm(submission).feedback" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Комментарий" />
                  </div>
                  <button type="button" class="mt-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white" @click="gradeSubmission(course.id, submission)">
                    Сохранить оценку
                  </button>
                </div>
                <p v-if="(teacherSubmissions[course.id] || []).length === 0" class="mt-3 text-sm text-slate-500">Сдач пока нет.</p>
              </div>
              <div class="mt-4 flex gap-3">
                <button type="button" class="rounded-lg border border-slate-300 px-3 py-2 text-sm hover:border-indigo-500" @click="editCourse(course)">
                  Редактировать
                </button>
                <button type="button" class="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-600 hover:bg-red-50" @click="deleteCourse(course)">
                  Удалить
                </button>
              </div>
            </div>
          </article>
        </div>
        <p v-if="!loading && courses.length === 0" class="mt-4 text-slate-500">У вас пока нет курсов.</p>
      </div>
    </section>
    <section v-if="isStudent" class="mt-8">
      <h2 class="text-xl font-bold">Мои курсы</h2>
      <div class="mt-4 grid gap-5">
        <article v-for="course in studentCourses" :key="course.id" class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 class="text-xl font-bold">{{ course.title }}</h3>
          <p class="mt-2 text-slate-600">{{ course.description || 'Описание не указано' }}</p>
          <div v-if="courseProgress[course.id]" class="mt-4 rounded-lg border border-indigo-100 bg-indigo-50 p-4">
            <p class="font-semibold">Успеваемость курса</p>
            <div class="mt-2 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
              <p>Прохождение: {{ courseProgress[course.id].course_percent }}%</p>
              <p>
                Итоговый балл: {{ courseProgress[course.id].final_score.earned }} /
                {{ courseProgress[course.id].final_score.max }}
                ({{ courseProgress[course.id].final_score.percent }}%)
              </p>
              <p>Уроки: {{ courseProgress[course.id].lessons.completed }} / {{ courseProgress[course.id].lessons.total }}</p>
              <p>Оценено заданий: {{ courseProgress[course.id].assignments.graded }} / {{ courseProgress[course.id].assignments.total }}</p>
            </div>
            <div class="mt-3">
              <p class="text-sm font-semibold">История успеваемости</p>
              <div v-for="item in courseProgress[course.id].history" :key="item.submission_id" class="mt-2 border-t border-indigo-100 pt-2 text-sm">
                <p class="font-medium">{{ item.assignment }}</p>
                <p class="text-slate-600">
                  {{ item.status === 'graded' ? 'Проверено' : 'Отправлено' }}
                  <span v-if="item.score !== null"> · {{ item.score }} / {{ item.max_score }}</span>
                </p>
                <p v-if="item.feedback" class="text-slate-600">Комментарий: {{ item.feedback }}</p>
              </div>
            </div>
          </div>
          <div class="mt-5 grid gap-4 md:grid-cols-2">
            <div class="rounded-lg border border-slate-200 p-4">
              <h4 class="font-semibold">План курса</h4>
              <div v-for="plan in plans[course.id] || []" :key="plan.id" class="mt-3 border-t border-slate-100 pt-3 first:border-0 first:pt-0">
                <p class="font-medium">{{ plan.order }}. {{ plan.title }}</p>
                <p v-if="plan.description" class="mt-1 text-sm text-slate-600">{{ plan.description }}</p>
                <p v-if="plan.start_date || plan.end_date" class="mt-1 text-xs text-slate-500">{{ plan.start_date || '...' }} — {{ plan.end_date || '...' }}</p>
              </div>
              <p v-if="(plans[course.id] || []).length === 0" class="mt-2 text-sm text-slate-500">План пока не добавлен.</p>
            </div>
            <div class="rounded-lg border border-slate-200 p-4">
              <h4 class="font-semibold">Расписание</h4>
              <div v-for="item in schedules[course.id] || []" :key="item.id" class="mt-3 border-t border-slate-100 pt-3 first:border-0 first:pt-0">
                <p class="font-medium">{{ item.title }}</p>
                <p class="mt-1 text-sm text-slate-600">{{ item.date }} · {{ item.start_time }}–{{ item.end_time }}</p>
                <p v-if="item.location" class="text-sm text-slate-600">Адрес: {{ item.location }}</p>
                <a v-if="item.online_link" :href="item.online_link" target="_blank" rel="noopener" class="text-sm text-indigo-600 underline">Онлайн-ссылка</a>
              </div>
              <p v-if="(schedules[course.id] || []).length === 0" class="mt-2 text-sm text-slate-500">Расписание пока не добавлено.</p>
            </div>
          </div>
          <div class="mt-5 space-y-3">
            <div class="rounded-lg border border-slate-200 p-4">
              <h4 class="font-semibold">Задания и тесты</h4>
              <div v-for="assignment in assignments[course.id] || []" :key="assignment.id" class="mt-3 rounded-lg bg-slate-50 p-4">
                <p class="font-medium">{{ assignment.is_test ? 'Тест' : 'Задание' }}: {{ assignment.title }}</p>
                <p v-if="assignment.description" class="mt-1 text-sm text-slate-600">{{ assignment.description }}</p>
                <p class="mt-1 text-xs text-slate-500">
                  Макс. балл: {{ assignment.max_score }}
                  <span v-if="assignment.due_date"> · срок: {{ new Date(assignment.due_date).toLocaleString() }}</span>
                </p>
                <div v-if="assignment.submission" class="mt-3 rounded-lg border border-slate-200 bg-white p-3 text-sm">
                  <p>
                    Статус:
                    <span v-if="assignment.submission.status === 'graded'" class="font-semibold text-emerald-700">Проверено</span>
                    <span v-else class="font-semibold text-amber-700">Отправлено на проверку</span>
                  </p>
                  <p v-if="assignment.submission.grade" class="mt-1">
                    Балл: {{ assignment.submission.grade.score }} / {{ assignment.max_score }}
                  </p>
                  <p v-if="assignment.submission.grade?.feedback" class="mt-1 text-slate-600">
                    Комментарий: {{ assignment.submission.grade.feedback }}
                  </p>
                  <a v-if="assignment.submission.file" :href="assignment.submission.file" target="_blank" rel="noopener" class="mt-2 inline-block text-indigo-600 underline">
                    Открыть отправленный файл
                  </a>
                </div>
                <div v-if="assignment.is_test" class="mt-3 space-y-3">
                  <div v-for="question in assignment.questions" :key="question.id" class="rounded-lg border border-slate-200 bg-white p-3">
                    <p class="text-sm font-medium">{{ question.order }}. {{ question.text }} <span class="text-slate-500">({{ question.points }} балл.)</span></p>
                    <div v-if="question.question_type === 'text'" class="mt-2">
                      <input
                        :value="(studentAnswers[assignment.id]?.[question.id] as string) || ''"
                        class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        @input="setQuestionAnswer(assignment.id, question.id, ($event.target as HTMLInputElement).value)"
                      />
                    </div>
                    <div v-else-if="question.question_type === 'single'" class="mt-2 space-y-1">
                      <label v-for="choice in question.choices" :key="choice" class="flex items-center gap-2 text-sm">
                        <input type="radio" :name="`q-${question.id}`" :value="choice" @change="setQuestionAnswer(assignment.id, question.id, choice)" />
                        {{ choice }}
                      </label>
                    </div>
                    <div v-else class="mt-2 space-y-1">
                      <label v-for="choice in question.choices" :key="choice" class="flex items-center gap-2 text-sm">
                        <input type="checkbox" :value="choice" @change="toggleMultipleAnswer(assignment.id, question.id, choice, $event)" />
                        {{ choice }}
                      </label>
                    </div>
                  </div>
                </div>
                <div v-else class="mt-3">
                  <textarea
                    :value="studentTextAnswers[assignment.id] || ''"
                    rows="4"
                    class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Введите ответ"
                    @input="setTextAnswer(assignment.id, ($event.target as HTMLTextAreaElement).value)"
                  ></textarea>
                </div>
                <label class="mt-3 block text-sm">
                  Файл ответа
                  <input type="file" class="mt-1 block text-sm" @change="onSubmissionFile(assignment.id, $event)" />
                </label>
                <button type="button" class="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" @click="submitAssignment(course.id, assignment)">
                  Отправить
                </button>
              </div>
              <p v-if="(assignments[course.id] || []).length === 0" class="mt-2 text-sm text-slate-500">Заданий пока нет.</p>
            </div>
            <div v-for="lesson in lessons[course.id] || []" :key="lesson.id" class="rounded-lg border border-slate-200 p-4">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <p class="font-semibold">{{ lesson.order }}. {{ lesson.title }}</p>
                  <p v-if="lesson.content" class="mt-2 text-sm text-slate-600">{{ lesson.content }}</p>
                </div>
                <span v-if="lesson.completed" class="rounded-full bg-emerald-100 px-2 py-1 text-xs font-semibold text-emerald-700">Завершён</span>
              </div>
              <a v-if="lesson.pdf" :href="lesson.pdf" target="_blank" rel="noopener" class="mt-3 inline-block text-sm text-indigo-600 underline">
                Просмотреть PDF
              </a>
              <button v-if="!lesson.completed" type="button" class="mt-3 block rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white" @click="completeLesson(course.id, lesson)">
                Отметить завершённым
              </button>
            </div>
            <p v-if="(lessons[course.id] || []).length === 0" class="text-slate-500">В этом курсе пока нет уроков.</p>
          </div>
        </article>
      </div>
    </section>
  </DefaultLayout>
</template>
