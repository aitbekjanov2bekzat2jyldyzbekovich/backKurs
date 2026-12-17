<script setup lang="ts">
import { useAlertStore } from '../../stores/alert'

const alerts = useAlertStore()
</script>

<template>
  <div
    aria-live="polite"
    class="pointer-events-none fixed right-4 top-20 z-[100] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2"
  >
    <TransitionGroup name="site-alert">
      <div
        v-for="alert in alerts.alerts"
        :key="alert.id"
        class="pointer-events-auto flex items-start gap-3 rounded-xl border p-4 shadow-lg"
        :class="{
          'border-emerald-200 bg-emerald-50 text-emerald-950': alert.kind === 'success',
          'border-red-200 bg-red-50 text-red-950': alert.kind === 'error',
          'border-sky-200 bg-sky-50 text-sky-950': alert.kind === 'info',
        }"
        :role="alert.kind === 'error' ? 'alert' : 'status'"
      >
        <span
          class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold"
          :class="{
            'bg-emerald-600 text-white': alert.kind === 'success',
            'bg-red-600 text-white': alert.kind === 'error',
            'bg-sky-600 text-white': alert.kind === 'info',
          }"
        >
          {{ alert.kind === 'success' ? '✓' : alert.kind === 'error' ? '!' : 'i' }}
        </span>
        <p class="flex-1 text-sm font-medium">{{ alert.message }}</p>
        <button
          aria-label="Закрыть"
          class="ml-1 text-lg leading-none opacity-60 transition hover:opacity-100"
          type="button"
          @click="alerts.dismiss(alert.id)"
        >
          ×
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.site-alert-enter-active,
.site-alert-leave-active {
  transition: opacity 180ms ease, transform 180ms ease;
}

.site-alert-enter-from,
.site-alert-leave-to {
  opacity: 0;
  transform: translateX(12px);
}
</style>
