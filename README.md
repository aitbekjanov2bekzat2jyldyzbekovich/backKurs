# lessionApp

Backend API проекта на Django REST Framework.

## Запуск локально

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
