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
