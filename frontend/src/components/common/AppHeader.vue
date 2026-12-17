<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import http from '../../api/http'
import { useAuthStore } from '../../stores/auth'
import { useAlertStore } from '../../stores/alert'

const auth = useAuthStore()
const alerts = useAlertStore()
const router = useRouter()
interface AppNotification {
  id: number
  event: string
  title: string
  message: string
  link: string
  is_read: boolean
  created_at: string
}

const notifications = ref<AppNotification[]>([])
const unreadCount = ref(0)
const notificationsOpen = ref(false)
const notificationError = ref('')
const toastNotifications = ref<AppNotification[]>([])
let pollingTimer: ReturnType<typeof setInterval> | undefined
let loadedNotifications = false
let seenNotificationIds = new Set<number>()
const toastTimers = new Map<number, number>()

function dismissToast(notificationId: number) {
  toastNotifications.value = toastNotifications.value.filter((item) => item.id !== notificationId)
}

function showToast(notification: AppNotification) {
  const previousTimer = toastTimers.get(notification.id)
  if (previousTimer) window.clearTimeout(previousTimer)
  toastNotifications.value = [
    notification,
    ...toastNotifications.value.filter((item) => item.id !== notification.id),
  ].slice(0, 3)
  const timer = window.setTimeout(() => {
    dismissToast(notification.id)
    toastTimers.delete(notification.id)
  }, 6000)
  toastTimers.set(notification.id, timer)
}

async function loadNotifications() {
  if (!auth.user?.is_active) return
  try {
    const { data } = await http.get('/notifications/')
    const nextNotifications = data.notifications as AppNotification[]
    if (loadedNotifications) {
      nextNotifications
        .filter((item) => !seenNotificationIds.has(item.id))
        .slice()
        .reverse()
        .forEach(showToast)
    } else {
      nextNotifications
        .filter((item) => !item.is_read && Date.now() - new Date(item.created_at).getTime() < 60_000)
        .slice(0, 3)
        .reverse()
        .forEach(showToast)
    }
    nextNotifications.forEach((item) => seenNotificationIds.add(item.id))
    notifications.value = nextNotifications
    unreadCount.value = data.unread_count
    loadedNotifications = true
    notificationError.value = ''
  } catch {
    notificationError.value = 'Не удалось загрузить уведомления.'
  }
}

async function selectNotification(notification: AppNotification) {
  try {
    if (!notification.is_read) {
      await http.patch(`/notifications/${notification.id}/read/`)
      notification.is_read = true
      unreadCount.value = Math.max(0, unreadCount.value - 1)
    }
    notificationsOpen.value = false
    if (notification.link) await router.push(notification.link)
  } catch {
    notificationError.value = 'Не удалось открыть уведомление.'
  }
}

async function markAllAsRead() {
  try {
    await http.post('/notifications/read-all/')
    notifications.value.forEach((notification) => {
      notification.is_read = true
    })
    unreadCount.value = 0
    alerts.success('Все уведомления прочитаны.')
    notificationError.value = ''
  } catch {
    notificationError.value = 'Не удалось отметить уведомления прочитанными.'
  }
}

async function clearNotifications() {
  try {
    await http.delete('/notifications/clear/')
    notifications.value = []
    toastNotifications.value = []
    unreadCount.value = 0
    toastTimers.forEach((timer) => window.clearTimeout(timer))
    toastTimers.clear()
    seenNotificationIds = new Set<number>()
    alerts.success('Уведомления очищены.')
    notificationError.value = ''
  } catch {
    notificationError.value = 'Не удалось очистить уведомления.'
  }
}

watch(
  () => auth.user?.id,
  (userId) => {
    if (pollingTimer) clearInterval(pollingTimer)
    toastTimers.forEach((timer) => window.clearTimeout(timer))
    toastTimers.clear()
    notifications.value = []
    toastNotifications.value = []
    unreadCount.value = 0
    notificationError.value = ''
    seenNotificationIds = new Set<number>()
    loadedNotifications = false
    if (userId && auth.user?.is_active) {
      void loadNotifications()
      pollingTimer = setInterval(() => void loadNotifications(), 15_000)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (pollingTimer) clearInterval(pollingTimer)
  toastTimers.forEach((timer) => window.clearTimeout(timer))
})

async function logout() {
  await auth.logout()
  await router.replace('/login')
}
</script>

<template>
  <header class="border-b border-slate-200 bg-white">
    <div class="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3 sm:flex-nowrap sm:px-6 sm:py-4">
      <RouterLink class="shrink-0 text-lg font-semibold tracking-tight text-slate-900" to="/">
        Lesson App
      </RouterLink>
      <nav aria-label="Основная навигация" class="flex flex-wrap items-center justify-end gap-2 text-xs text-slate-600 sm:gap-5 sm:text-sm">
        <template v-if="auth.user?.is_active">
          <RouterLink class="transition hover:text-slate-950" to="/dashboard">Кабинет</RouterLink>
          <RouterLink v-if="auth.user.role === 'admin'" class="transition hover:text-slate-950" to="/admin">Админ-панель</RouterLink>
          <div class="relative">
            <button
              aria-label="Уведомления"
              :aria-expanded="notificationsOpen"
              class="relative rounded-lg border border-slate-300 px-3 py-1.5 transition hover:border-slate-400"
              type="button"
              @click="notificationsOpen = !notificationsOpen"
            >
              Уведомления
              <span v-if="unreadCount" class="ml-1 rounded-full bg-red-600 px-1.5 py-0.5 text-xs text-white">
                {{ unreadCount > 99 ? '99+' : unreadCount }}
              </span>
            </button>
            <section
              v-if="notificationsOpen"
              aria-label="Список уведомлений"
              class="absolute right-0 top-full z-40 mt-2 max-h-[28rem] w-[min(24rem,calc(100vw-2rem))] overflow-y-auto rounded-xl border border-slate-200 bg-white p-3 text-left shadow-xl sm:w-96"
            >
              <div class="flex items-center justify-between gap-3">
                <h2 class="font-semibold text-slate-900">Уведомления</h2>
                <div v-if="notifications.length" class="flex items-center gap-3">
                  <button
                    v-if="unreadCount"
                    class="text-xs font-medium text-indigo-600 hover:text-indigo-800"
                    type="button"
                    @click="markAllAsRead"
                  >
                    Прочитать все
                  </button>
                  <button
                    class="text-xs font-medium text-red-600 hover:text-red-800"
                    type="button"
                    @click="clearNotifications"
                  >
                    Очистить все
                  </button>
                </div>
              </div>
              <p v-if="notificationError" class="mt-2 text-sm text-red-600">{{ notificationError }}</p>
              <p v-if="!notifications.length && !notificationError" class="mt-4 text-sm text-slate-500">
                Пока уведомлений нет.
              </p>
              <button
                v-for="notification in notifications"
                :key="notification.id"
                class="mt-2 block w-full rounded-lg p-3 text-left transition hover:bg-slate-50"
                :class="notification.is_read ? 'bg-white' : 'bg-indigo-50'"
                type="button"
                @click="selectNotification(notification)"
              >
                <span class="flex items-start justify-between gap-2">
                  <span class="font-medium text-slate-900">{{ notification.title }}</span>
                  <span v-if="!notification.is_read" aria-label="Новое" class="mt-1 h-2 w-2 shrink-0 rounded-full bg-indigo-600" />
                </span>
                <span class="mt-1 block text-sm text-slate-600">{{ notification.message }}</span>
                <time class="mt-2 block text-xs text-slate-400">{{ new Date(notification.created_at).toLocaleString('ru-RU') }}</time>
              </button>
            </section>
          </div>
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
  <div class="pointer-events-none fixed right-4 top-20 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2">
    <div
      v-for="notification in toastNotifications"
      :key="notification.id"
      class="pointer-events-auto rounded-xl border border-indigo-200 bg-white p-4 shadow-lg"
      role="status"
    >
      <div class="flex items-start justify-between gap-3">
        <div>
          <p class="font-semibold text-slate-900">{{ notification.title }}</p>
          <p class="mt-1 text-sm text-slate-600">{{ notification.message }}</p>
        </div>
        <button
          aria-label="Закрыть уведомление"
          class="text-slate-400 hover:text-slate-700"
          type="button"
          @click="dismissToast(notification.id)"
        >
          ×
        </button>
      </div>
    </div>
  </div>
</template>
