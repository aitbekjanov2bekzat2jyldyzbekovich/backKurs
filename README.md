# lessionApp

Backend API проекта на Django REST Framework.

## Backend

В PowerShell из корня проекта:

```powershell
cd .\backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Перед запуском откройте `backend\.env` и замените `DJANGO_SECRET_KEY` на
случайный секрет. Затем выполните:

```powershell
python manage.py migrate
python manage.py runserver
```

Проверка API: `GET http://127.0.0.1:8000/api/health/`.

## Frontend

В отдельном терминале из корня проекта:

```powershell
cd .\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Для локальной разработки Vite проксирует запросы `/api` на Django
(`http://127.0.0.1:8000`). Запустите backend, чтобы обращаться к API.

В `frontend/src` находятся общая Axios-конфигурация (`api`), общие компоненты
(`components/common`), layout (`layouts`), маршруты (`router`) и страницы (`views`).

## Публикация в интернет

Проект подготовлен для:

- **Render** — backend Django и PostgreSQL;
- **Vercel** — frontend Vue/Vite.

### Backend на Render

1. На GitHub отправьте код в репозиторий.
2. В Render выберите **Blueprint** и укажите файл `render.yaml`.
3. После создания Render запросит значения для:
   - `DJANGO_ALLOWED_HOSTS`;
   - `CORS_ALLOWED_ORIGINS`;
   - `CSRF_TRUSTED_ORIGINS`.
4. Укажите домен Render в `DJANGO_ALLOWED_HOSTS`, например:
   `lessionapp-api.onrender.com`.
5. Укажите домен Vercel в CORS и CSRF без пути, например:
   `https://lessionapp.vercel.app`.

### Frontend на Vercel

1. Импортируйте репозиторий и задайте Root Directory `frontend`.
2. Добавьте переменную окружения:
   `VITE_API_BASE_URL=https://lessionapp-api.onrender.com/api`.
3. Vercel использует [vercel.json](frontend/vercel.json) для маршрутизации Vue.

### Локальная production-сборка frontend

```powershell
cd frontend
npm run build
```

### Локальная проверка backend production-настроек

```powershell
cd backend
python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py check --deploy
```
