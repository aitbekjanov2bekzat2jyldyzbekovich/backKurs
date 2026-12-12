<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import DefaultLayout from '../layouts/DefaultLayout.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const inviteCode = typeof router.currentRoute.value.query.invite === 'string'
  ? router.currentRoute.value.query.invite
  : ''
const error = ref('')
const form = reactive({
  username: '',
  email: '',
  password: '',
  password_confirm: '',
  first_name: '',
  last_name: '',
})

async function submit() {
  error.value = ''
  try {
    await auth.register({ ...form, invite_code: inviteCode })
    await router.replace('/dashboard')
  } catch (e: any) {
    error.value = e?.response?.data?.detail || 'Не удалось зарегистрироваться.'
  }
}
</script>

<template>
  <DefaultLayout>
    <div class="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <h1 class="text-2xl font-bold">Регистрация</h1>
      <form class="mt-6 grid gap-4 sm:grid-cols-2" @submit.prevent="submit">
        <label class="block text-sm font-medium sm:col-span-2">
          Логин
          <input v-model="form.username" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required />
        </label>
        <label class="block text-sm font-medium sm:col-span-2">
          Email
          <input v-model="form.email" type="email" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label class="block text-sm font-medium">
          Имя
          <input v-model="form.first_name" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label class="block text-sm font-medium">
          Фамилия
          <input v-model="form.last_name" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label class="block text-sm font-medium">
          Пароль
          <input v-model="form.password" type="password" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required autocomplete="new-password" />
        </label>
        <label class="block text-sm font-medium sm:col-span-2">
          Повторите пароль
          <input v-model="form.password_confirm" type="password" class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2" required autocomplete="new-password" />
        </label>
        <p v-if="error" class="text-sm text-red-600 sm:col-span-2">{{ error }}</p>
        <button class="rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white disabled:opacity-60 sm:col-span-2" :disabled="auth.loading">
          {{ auth.loading ? 'Регистрируем...' : 'Зарегистрироваться' }}
        </button>
      </form>
    </div>
  </DefaultLayout>
</template>
