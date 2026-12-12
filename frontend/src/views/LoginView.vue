<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DefaultLayout from '../layouts/DefaultLayout.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const error = ref('')

async function submit() {
  error.value = ''
  try {
    const user = await auth.login(username.value, password.value)
    const requestedRedirect = typeof route.query.redirect === 'string' ? route.query.redirect : null
    await router.replace(requestedRedirect || (user.role === 'admin' ? '/admin' : '/dashboard'))
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось войти.'
  }
}
</script>

<template>
  <DefaultLayout>
    <div class="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <h1 class="text-2xl font-bold">Вход</h1>
      <form class="mt-6 space-y-4" @submit.prevent="submit">
        <label class="block text-sm font-medium">
          Логин
          <input v-model="username" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required autocomplete="username" />
        </label>
        <label class="block text-sm font-medium">
          Пароль
          <input v-model="password" type="password" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required autocomplete="current-password" />
        </label>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <button class="w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white disabled:opacity-60" :disabled="auth.loading">
          {{ auth.loading ? 'Входим...' : 'Войти' }}
        </button>
      </form>
      <p class="mt-4 text-center text-xs text-slate-500">
        Учётную запись ученика можно создать только по ссылке-приглашению от учителя.
      </p>
    </div>
  </DefaultLayout>
</template>
