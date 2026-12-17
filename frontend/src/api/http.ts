import axios from 'axios'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 10000,
  headers: {
    Accept: 'application/json',
  },
})

http.interceptors.request.use((config) => {
  const access = localStorage.getItem('access_token')
  if (access) {
    config.headers.Authorization = `Bearer ${access}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    if (error.response?.status !== 401 || originalRequest?._retry) {
      return Promise.reject(error)
    }

    const refresh = localStorage.getItem('refresh_token')
    if (!refresh) {
      return Promise.reject(error)
    }

    try {
      originalRequest._retry = true
      const response = await axios.post(
        `${import.meta.env.VITE_API_BASE_URL || '/api'}/auth/refresh/`,
        { refresh },
      )
      localStorage.setItem('access_token', response.data.access)
      originalRequest.headers.Authorization = `Bearer ${response.data.access}`
      return http(originalRequest)
    } catch {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('auth_user')
      return Promise.reject(error)
    }
  },
)

export default http
