<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const route = useRoute()
const shouldAnimatePage = computed(() => auth.user?.role === 'teacher'
  || auth.user?.role === 'student'
  || (Array.isArray(route.meta.roles)
    && (route.meta.roles.includes('teacher') || route.meta.roles.includes('student'))))
</script>

<template>
  <RouterView v-slot="{ Component }">
    <Transition :name="shouldAnimatePage ? 'app-page' : ''" mode="out-in">
      <component :is="Component" :key="route.fullPath" />
    </Transition>
  </RouterView>
</template>
