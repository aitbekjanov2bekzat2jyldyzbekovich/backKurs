<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function logout() {
  await auth.logout()
  await router.replace('/login')
}
</script>

<template>
  <header class="border-b border-slate-200 bg-white">
    <div class="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
      <RouterLink class="text-lg font-semibold tracking-tight text-slate-900" to="/">
        Lesson App
      </RouterLink>
      <nav aria-label="Основная навигация" class="flex items-center gap-5 text-sm text-slate-600">
        <template v-if="auth.user?.is_active">
          <RouterLink class="transition hover:text-slate-950" to="/dashboard">Кабинет</RouterLink>
          <RouterLink v-if="auth.user.role === 'admin'" class="transition hover:text-slate-950" to="/admin">Админ-панель</RouterLink>
          <button class="rounded-lg border border-slate-300 px-3 py-1.5 transition hover:border-slate-400" type="button" @click="logout">
            Выйти
          </button>
        </template>
        <template v-else>
          <RouterLink class="transition hover:text-slate-950" to="/login">Войти</RouterLink>
        </template>
      </nav>
    </div>
  </header>
</template>
