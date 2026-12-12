import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
import DashboardView from '../views/DashboardView.vue'
import AdminView from '../views/AdminView.vue'
import InviteView from '../views/InviteView.vue'
import StudentCourseView from '../views/StudentCourseView.vue'
import CourseEditView from '../views/CourseEditView.vue'
import TeacherCourseView from '../views/TeacherCourseView.vue'
import TeacherCourseStudentsView from '../views/TeacherCourseStudentsView.vue'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      redirect: () => {
        const auth = useAuthStore()
        if (!auth.user?.is_active) return '/login'
        if (auth.user.role === 'admin') return '/admin'
        return '/dashboard'
      },
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: RegisterView,
      meta: { guestOnly: true, inviteRequired: true },
    },
    {
      path: '/invite/:code',
      name: 'invite',
      component: InviteView,
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: DashboardView,
      meta: { requiresAuth: true },
    },
    {
      path: '/courses/:id',
      name: 'student-course',
      component: StudentCourseView,
      meta: { requiresAuth: true, roles: ['student'] },
    },
    {
      path: '/courses/:id/edit',
      name: 'course-edit',
      component: CourseEditView,
      meta: { requiresAuth: true, roles: ['teacher', 'admin'] },
    },
    {
      path: '/teacher/courses/:id',
      name: 'teacher-course',
      component: TeacherCourseView,
      meta: { requiresAuth: true, roles: ['teacher', 'admin'] },
    },
    {
      path: '/teacher/courses/:id/students',
      name: 'teacher-course-students',
      component: TeacherCourseStudentsView,
      meta: { requiresAuth: true, roles: ['teacher', 'admin'] },
    },
    {
      path: '/admin',
      name: 'admin',
      component: AdminView,
      meta: { requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/login',
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  const user = auth.user

  if (to.meta.requiresAuth && (!user || !user.is_active)) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.guestOnly && user?.is_active) {
    return { name: user.role === 'admin' ? 'admin' : 'dashboard' }
  }
  if (to.meta.inviteRequired && typeof to.query.invite !== 'string') {
    return { name: 'login' }
  }
  if (Array.isArray(to.meta.roles) && user && !to.meta.roles.includes(user.role)) {
    return { name: 'dashboard' }
  }
})

export default router
