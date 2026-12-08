<script setup lang="ts">
import { useAuthStore } from '../stores/auth'
import DefaultLayout from '../layouts/DefaultLayout.vue'

const auth = useAuthStore()
</script>

<template>
  <DefaultLayout>
    <section class="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <p class="text-sm font-semibold uppercase tracking-wide text-indigo-600">Личный кабинет</p>
      <h1 class="mt-2 text-3xl font-bold">{{ auth.user?.first_name || auth.user?.username }}</h1>
      <p class="mt-3 text-slate-600">Роль: {{ auth.user?.role }}</p>
    </section>
  </DefaultLayout>
</template>
