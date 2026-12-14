<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'
import { useAlertStore } from '../stores/alert'
import DefaultLayout from '../layouts/DefaultLayout.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const alerts = useAlertStore()
const loading = ref(true)
const error = ref('')
const invite = ref<any>(null)

async function loadInvite() {
  loading.value = true
  error.value = ''
  try {
    const code = String(route.params.code)
    const { data } = await http.get(`/invites/${code}/`)
    invite.value = data
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Приглашение недоступно.'
  } finally {
    loading.value = false
  }
}

async function joinCourse() {
  error.value = ''
  try {
    await http.post(`/invites/${String(route.params.code)}/join/`)
    alerts.success('Вы присоединились к курсу.')
    await router.replace('/dashboard')
  } catch (e: any) {
    const message = e.response?.data?.detail || 'Не удалось присоединиться к курсу.'
    error.value = message
    alerts.error(message)
  }
}

async function switchAccount() {
  try {
    await auth.logout()
    await router.replace(`/invite/${String(route.params.code)}`)
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось выйти из аккаунта.'
  }
}

onMounted(loadInvite)
</script>

<template>
  <DefaultLayout>
    <div class="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <p v-if="loading" class="text-slate-500">Проверяем приглашение...</p>
      <p v-else-if="error" class="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-red-700">{{ error }}</p>
      <template v-else-if="invite">
        <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Приглашение на курс</p>
        <img v-if="invite.course.cover" :src="invite.course.cover" :alt="invite.course.title" class="mt-5 h-48 w-full rounded-xl object-cover" />
        <h1 class="mt-5 text-3xl font-bold">{{ invite.course.title }}</h1>
        <p class="mt-3 text-slate-600">{{ invite.course.description || 'Описание не указано.' }}</p>
        <p class="mt-3 text-sm text-slate-500">
          {{ invite.course.format === 'online' ? 'Формат: онлайн' : `Формат: офлайн · ${invite.course.address}` }}
        </p>

        <button v-if="auth.user?.is_active && auth.user.role === 'student'" type="button" class="mt-6 rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white" @click="joinCourse">
          Записаться на курс
        </button>
        <div v-else-if="!auth.user?.is_active" class="mt-6 flex flex-wrap gap-3">
          <RouterLink :to="{ name: 'login', query: { redirect: `/invite/${String(route.params.code)}` } }" class="rounded-lg border border-slate-300 px-5 py-2.5 font-semibold text-slate-700">
            Войти как ученик
          </RouterLink>
          <RouterLink :to="{ name: 'register', query: { invite: String(route.params.code) } }" class="rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white">
            Создать аккаунт и записаться
          </RouterLink>
        </div>
        <div v-else class="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p class="text-sm text-amber-800">Сейчас выполнен вход не как ученик. Войдите в аккаунт ученика или создайте новый.</p>
          <button type="button" class="mt-3 rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white" @click="switchAccount">
            Выйти и продолжить
          </button>
        </div>
      </template>
    </div>
  </DefaultLayout>
</template>
