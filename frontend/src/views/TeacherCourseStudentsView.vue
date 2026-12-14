<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import DefaultLayout from '../layouts/DefaultLayout.vue'
import { useAlertStore } from '../stores/alert'

interface Course {
  id: number
  title: string
}

interface Student {
  id: number
  username: string
  first_name: string
  last_name: string
  email: string
  joined_at: string
}

interface Assignment {
  id: number
  title: string
  questions: Array<{ id: number; text: string }>
}

interface Submission {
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

const route = useRoute()
const router = useRouter()
const alerts = useAlertStore()
const courseId = computed(() => Number(route.params.id))
const course = ref<Course | null>(null)
const students = ref<Student[]>([])
const assignments = ref<Assignment[]>([])
const submissions = ref<Submission[]>([])
const loading = ref(true)
const savingSubmissionId = ref<number | null>(null)
const error = ref('')
const selectedStudentId = ref<number | null>(null)
const gradeForms = reactive<Record<number, { score: string; feedback: string }>>({})
const selectedStudent = computed(() => students.value.find((student) => student.id === selectedStudentId.value) || null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [coursesResponse, studentsResponse, submissionsResponse, assignmentsResponse] = await Promise.all([
      http.get('/teacher/courses/'),
      http.get(`/teacher/courses/${courseId.value}/students/`),
      http.get(`/teacher/courses/${courseId.value}/submissions/`),
      http.get(`/teacher/courses/${courseId.value}/assignments/`),
    ])
    course.value = (coursesResponse.data as Course[]).find((item) => item.id === courseId.value) || null
    if (!course.value) {
      error.value = 'Курс не найден.'
      return
    }
    students.value = studentsResponse.data
    submissions.value = submissionsResponse.data
    assignments.value = assignmentsResponse.data
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось загрузить учеников и их задания.'
  } finally {
    loading.value = false
  }
}

function getStudentSubmissions(studentId: number) {
  return submissions.value.filter((submission) => submission.student.id === studentId)
}

function getGradeForm(submission: Submission) {
  if (!gradeForms[submission.id]) {
    gradeForms[submission.id] = {
      score: submission.grade?.score || '',
      feedback: submission.grade?.feedback || '',
    }
  }
  return gradeForms[submission.id]
}

function getQuestionText(assignmentId: number, questionId: string) {
  const assignment = assignments.value.find((item) => item.id === assignmentId)
  return assignment?.questions.find((question) => String(question.id) === questionId)?.text || `Вопрос ${questionId}`
}

async function saveGrade(submission: Submission) {
  error.value = ''
  savingSubmissionId.value = submission.id
  try {
    const { data } = await http.patch(`/teacher/submissions/${submission.id}/grade/`, getGradeForm(submission))
    const index = submissions.value.findIndex((item) => item.id === submission.id)
    if (index !== -1) submissions.value[index] = data
    alerts.success('Оценка сохранена.')
  } catch (e: any) {
    const message = e?.response?.data?.detail || 'Не удалось сохранить оценку.'
    error.value = message
    alerts.error(message)
  } finally {
    savingSubmissionId.value = null
  }
}

onMounted(load)
</script>

<template>
  <DefaultLayout>
    <p v-if="loading" class="mt-6 text-slate-500">Загрузка учеников...</p>
    <p v-else-if="error && !course" class="mt-6 rounded-lg bg-red-50 px-4 py-3 text-red-700">{{ error }}</p>

    <section v-else-if="course" class="mt-5 grid items-start gap-6 lg:grid-cols-[250px_minmax(0,1fr)]">
      <aside class="h-fit rounded-2xl border border-slate-200 bg-white p-4 shadow-sm md:sticky md:top-24">
        <p class="px-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Разделы курса</p>
        <nav class="mt-3 grid gap-1" aria-label="Навигация по курсу">
          <RouterLink :to="`/teacher/courses/${course.id}#course-info`" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Информация о курсе</RouterLink>
          <RouterLink :to="`/teacher/courses/${course.id}#course-schedule`" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Расписание</RouterLink>
          <RouterLink :to="`/teacher/courses/${course.id}#course-lessons`" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Уроки</RouterLink>
          <RouterLink :to="`/teacher/courses/${course.id}#course-assignments`" class="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700">Задания и тесты</RouterLink>
          <RouterLink :to="`/teacher/courses/${course.id}/students`" class="rounded-lg bg-indigo-600 px-3 py-2.5 text-sm font-semibold text-white">Ученики · проверка</RouterLink>
        </nav>
        <button type="button" class="mt-4 w-full rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700"
          @click="router.push('/dashboard')">
          Мои курсы
        </button>
      </aside>

      <div>
        <header class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Ученики курса</p>
          <h1 class="mt-1 text-3xl font-bold">{{ course.title }}</h1>
          <p class="mt-2 text-slate-600">Выберите ученика, чтобы проверить выполненные задания и оценки.</p>
        </header>

        <p v-if="error" class="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{{ error }}</p>

        <template v-if="selectedStudent">
          <button type="button" class="mt-5 text-sm font-semibold text-indigo-600 hover:text-indigo-800" @click="selectedStudentId = null">
            ← К списку учеников
          </button>
          <article class="mt-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
            <div class="border-b border-slate-100 pb-4">
              <h2 class="text-xl font-bold">{{ [selectedStudent.first_name, selectedStudent.last_name].filter(Boolean).join(' ') || selectedStudent.username }}</h2>
              <p class="mt-1 text-sm text-slate-500">{{ selectedStudent.username }}<span v-if="selectedStudent.email"> · {{ selectedStudent.email }}</span></p>
              <p class="mt-2 text-xs text-slate-500">Записался {{ new Date(selectedStudent.joined_at).toLocaleDateString('ru-RU') }}</p>
            </div>
            <div v-if="getStudentSubmissions(selectedStudent.id).length" class="mt-4 grid gap-4">
              <article v-for="submission in getStudentSubmissions(selectedStudent.id)" :key="submission.id" class="rounded-xl bg-slate-50 p-4">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <h3 class="font-semibold">{{ submission.assignment.is_test ? 'Тест' : 'Задание' }}: {{ submission.assignment.title }}</h3>
                  <span class="rounded-full px-2.5 py-1 text-xs font-semibold"
                    :class="submission.status === 'graded' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'">
                    {{ submission.status === 'graded' ? 'Проверено' : submission.status === 'draft' ? 'Черновик' : 'На проверке' }}
                  </span>
                </div>
                <p class="mt-1 text-xs text-slate-500">Отправлено: {{ new Date(submission.submitted_at).toLocaleString('ru-RU') }}</p>
                <p v-if="submission.answer" class="mt-3 whitespace-pre-wrap text-sm text-slate-700">Ответ: {{ submission.answer }}</p>
                <div v-if="Object.keys(submission.answers || {}).length" class="mt-3 grid gap-2">
                  <div v-for="(answer, questionId) in submission.answers" :key="questionId" class="rounded-lg border border-slate-200 bg-white p-3">
                    <p class="text-sm font-medium">{{ getQuestionText(submission.assignment.id, String(questionId)) }}</p>
                    <p class="mt-1 whitespace-pre-wrap text-sm text-slate-600">{{ Array.isArray(answer) ? answer.join(', ') : answer }}</p>
                  </div>
                </div>
                <a v-if="submission.file" :href="submission.file" target="_blank" rel="noopener" class="mt-3 inline-block text-sm font-semibold text-indigo-600 underline">
                  Открыть прикреплённый файл
                </a>
                <div class="mt-4 grid gap-3 border-t border-slate-200 pt-4 md:grid-cols-[140px_minmax(0,1fr)_auto] md:items-end">
                  <label>
                    <span class="text-sm font-medium">Баллы (макс. {{ submission.assignment.max_score }})</span>
                    <input v-model="getGradeForm(submission).score" type="number" min="0" :max="submission.assignment.max_score" step="0.01"
                      class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
                  </label>
                  <label>
                    <span class="text-sm font-medium">Комментарий ученику</span>
                    <input v-model="getGradeForm(submission).feedback" class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
                  </label>
                  <button type="button" :disabled="savingSubmissionId === submission.id || !getGradeForm(submission).score"
                    class="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white disabled:opacity-50" @click="saveGrade(submission)">
                    {{ savingSubmissionId === submission.id ? 'Сохранение...' : 'Сохранить оценку' }}
                  </button>
                </div>
                <p v-if="submission.grade" class="mt-2 text-sm text-emerald-700">Текущая оценка: {{ submission.grade.score }} / {{ submission.assignment.max_score }}</p>
              </article>
            </div>
            <p v-else class="mt-4 text-sm text-slate-500">Ученик пока не отправил задания.</p>
          </article>
        </template>
        <div v-else-if="students.length" class="mt-5 grid gap-3 sm:grid-cols-2">
          <button v-for="student in students" :key="student.id" type="button"
            class="rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-indigo-300 hover:shadow-md"
            @click="selectedStudentId = student.id">
            <span class="block text-lg font-bold">{{ [student.first_name, student.last_name].filter(Boolean).join(' ') || student.username }}</span>
            <span class="mt-1 block text-sm text-slate-500">{{ student.username }}<span v-if="student.email"> · {{ student.email }}</span></span>
            <span class="mt-3 block text-sm font-semibold text-indigo-600">{{ getStudentSubmissions(student.id).length }} сданных работ · Открыть →</span>
          </button>
        </div>
        <p v-else class="mt-5 rounded-xl border border-slate-200 bg-white p-4 text-slate-500 sm:p-6">На курс пока никто не записался.</p>
      </div>
    </section>
  </DefaultLayout>
</template>
