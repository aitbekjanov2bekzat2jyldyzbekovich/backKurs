<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'
import DefaultLayout from '../layouts/DefaultLayout.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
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
    await router.replace('/dashboard')
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Не удалось присоединиться к курсу.'
  }
}

onMounted(loadInvite)
</script>

<template>
  <DefaultLayout>
    <div class="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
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

        <button v-if="auth.user?.is_active" type="button" class="mt-6 rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white" @click="joinCourse">
          Записаться на курс
        </button>
        <RouterLink v-else :to="{ name: 'register', query: { invite: String(route.params.code) } }" class="mt-6 inline-block rounded-lg bg-indigo-600 px-5 py-2.5 font-semibold text-white">
          Зарегистрироваться и записаться
        </RouterLink>
      </template>
    </div>
  </DefaultLayout>
</template>
