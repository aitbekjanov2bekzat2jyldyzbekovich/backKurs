<script setup lang="ts">
import AppFooter from '../components/common/AppFooter.vue'
import AppHeader from '../components/common/AppHeader.vue'
</script>

<template>
  <div class="flex min-h-screen flex-col bg-slate-50 text-slate-900">
    <AppHeader />
    <main class="mx-auto w-full max-w-6xl flex-1 px-6 py-12">
      <slot />
    </main>
    <AppFooter />
  </div>
</template>
