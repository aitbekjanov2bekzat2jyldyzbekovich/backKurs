<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppFooter from '../components/common/AppFooter.vue'
import AppHeader from '../components/common/AppHeader.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const isAnimatedLayout = computed(() => auth.user?.role === 'teacher'
  || auth.user?.role === 'student'
  || (Array.isArray(route.meta.roles)
    && (route.meta.roles.includes('teacher') || route.meta.roles.includes('student'))))
</script>

<template>
  <div class="flex min-h-screen flex-col bg-slate-50 text-slate-900" :class="{ 'animated-layout': isAnimatedLayout }">
    <AppHeader />
    <main class="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
      <slot />
    </main>
    <AppFooter />
  </div>
</template>
