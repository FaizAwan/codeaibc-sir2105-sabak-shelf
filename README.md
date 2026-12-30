# SabakShelf

Multi-school library: books, lessons, YouTube videos, PDFs, quizzes and progress. Django 5.2 + PostgreSQL 16.

## First time on a new PC
```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env
```
Fill in `.env`: any long random `SECRET_KEY` and `DB_PASSWORD`, `DEBUG=1`, and the super admin login.

## Run on this PC (Docker Desktop must be open)
```
docker compose up -d db
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py ensure_superadmin
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver 127.0.0.1:8020
```
Open http://127.0.0.1:8020/login/. The super admin login is in `.env`; `seed_demo` prints the demo logins once.

## Tests
```
docker compose --profile test up -d db-test
.venv\Scripts\python -m pytest -n 4
```

## First steps as super admin
1. Plans: write your account numbers under "How schools pay you".
2. Books: add a book, paste its chapter list, then "Edit content" on each lesson.
3. Schools: add a school, tick its books, and give the school admin their login.
4. The school adds teachers and students, then opens lessons for students.
