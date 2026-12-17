import { defineStore } from 'pinia'
import { ref } from 'vue'
import http from '../api/http'

export type UserRole = 'admin' | 'teacher' | 'student'

export interface AuthUser {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  role: UserRole
  is_active: boolean
}

export const useAuthStore = defineStore('auth', () => {
  const storedUser = localStorage.getItem('auth_user')
  const accessToken = localStorage.getItem('access_token')
  let initialUser: AuthUser | null = null

  if (storedUser && accessToken) {
    try {
      initialUser = JSON.parse(storedUser) as AuthUser
    } catch {
      localStorage.removeItem('auth_user')
    }
  } else {
    localStorage.removeItem('auth_user')
  }

  const user = ref<AuthUser | null>(initialUser)
  const loading = ref(false)

  function saveSession(payload: { user: AuthUser; access: string; refresh: string }) {
    user.value = payload.user
    localStorage.setItem('auth_user', JSON.stringify(payload.user))
    localStorage.setItem('access_token', payload.access)
    localStorage.setItem('refresh_token', payload.refresh)
  }

  async function register(form: Record<string, string>) {
    loading.value = true
    try {
      const { data } = await http.post('/auth/register/', form)
      saveSession(data)
      return data.user as AuthUser
    } finally {
      loading.value = false
    }
  }

  async function login(username: string, password: string) {
    loading.value = true
    try {
      const { data } = await http.post('/auth/login/', { username, password })
      saveSession(data)
      return data.user as AuthUser
    } finally {
      loading.value = false
    }
  }

  async function logout() {
    const refresh = localStorage.getItem('refresh_token')
    try {
      if (refresh) {
        await http.post('/auth/logout/', { refresh })
      }
    } finally {
      user.value = null
      localStorage.removeItem('auth_user')
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
    }
  }

  async function loadCurrentUser() {
    try {
      const { data } = await http.get('/auth/me/')
      user.value = data.user
      localStorage.setItem('auth_user', JSON.stringify(data.user))
    } catch {
      await logout()
    }
  }

  return { user, loading, register, login, logout, loadCurrentUser }
})
