import { defineStore } from 'pinia'
import { ref } from 'vue'

export type AlertKind = 'success' | 'error' | 'info'

export interface SiteAlert {
  id: number
  kind: AlertKind
  message: string
}

export const useAlertStore = defineStore('alert', () => {
  const alerts = ref<SiteAlert[]>([])
  const timers = new Map<number, number>()
  let nextId = 1

  function dismiss(id: number) {
    alerts.value = alerts.value.filter((alert) => alert.id !== id)
    const timer = timers.get(id)
    if (timer) window.clearTimeout(timer)
    timers.delete(id)
  }

  function show(message: string, kind: AlertKind = 'success', duration = 4000) {
    const id = nextId++
    alerts.value = [{ id, kind, message }, ...alerts.value].slice(0, 4)
    const timer = window.setTimeout(() => dismiss(id), duration)
    timers.set(id, timer)
  }

  function success(message: string, duration = 4000) {
    show(message, 'success', duration)
  }

  function error(message: string, duration = 5000) {
    show(message, 'error', duration)
  }

  function info(message: string, duration = 4000) {
    show(message, 'info', duration)
  }

  function clear() {
    alerts.value = []
    timers.forEach((timer) => window.clearTimeout(timer))
    timers.clear()
  }

  return { alerts, dismiss, show, success, error, info, clear }
})
