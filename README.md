# lessionApp (Django)

Локально: `cd backend`, `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py runserver`.

Публикация: база на Neon, приложение на Render (Blueprint, `render.yaml`).
Переменные: `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS` (имя.onrender.com), `CSRF_TRUSTED_ORIGINS` (https://имя.onrender.com).
Администратор: `python manage.py createsuperuser` с `DATABASE_URL` от Neon.
