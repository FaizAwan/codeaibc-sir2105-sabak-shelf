# SabakShelf SaaS v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the multi-school SabakShelf web app described in the spec.

**Architecture:** One Django project with five apps. All content visibility goes through `library/access.py`; all plan rules go through `billing/services.py`. Pages are server-rendered with the demo's CSS.

**Tech Stack:** Python 3.12, Django 5.2, PostgreSQL 16, psycopg 3, Pillow, gunicorn, whitenoise, pytest-django, Docker Compose.

**Spec:** `specs/2026-12-20-sabakshelf-saas.md`

## Global Constraints
- Project root `C:\Users\user\Desktop\sabakshelf`, its own local git repository; never pushed without the owner asking.
- Tests run on PostgreSQL, never SQLite. Compose publishes the DB on `127.0.0.1:5433`.
- The school always comes from `request.user.school`; another school's object returns 404.
- Uploads live in `PRIVATE_MEDIA_ROOT`, which has no URL. PDF maximum 50 MB, must start with `%PDF-`. Images (logo, cover, receipt): JPEG, PNG or WebP, 5 MB.
- A `licensed` PDF must have an owner school (form + DB constraint).
- Pilot Rs 0, 30 days, 1 class, 2 subjects, 60 students. School Rs 4,999/month. Campus custom. Grace 3 days. Quiz pass 50%. Labels: 80+ On track, 60+ Keep going, below 60 Needs help.
- Dates use Asia/Karachi. Secrets come only from `.env` (git-ignored); `.env.example` has blanks.
- The line "Not affiliated with Oxford University Press" stays in the footer.

## Review Focus
1. A school at its limit imports a CSV that goes over: the whole file is refused with the number of free places, and nothing is half-imported. (Task 5)
2. YouTube links pasted as `youtu.be`, Shorts, embed, live or with `&t=` / playlist parts all work; other sites are refused. (Task 3)
3. A student double-taps "Submit quiz" or submits an unfinished quiz: one attempt is saved; an unfinished one returns with the answers kept. (Task 6)
4. A book is unassigned or a lesson archived while a student has it open: the next click gives 404, and past results remain. (Task 6)
5. Two approve clicks on the same receipt extend the plan only once. (Task 7)

## File Structure
```
config/        settings.py, urls.py, wsgi.py
accounts/      models.py (User), auth.py (login, throttle), decorators.py, views.py
schools/       models.py (School, ClassLevel, Subject, TeachingAssignment, DemoRequest), services.py (students, CSV), views.py
library/       models.py (books to quizzes, approvals), access.py, youtube.py, validators.py, views_admin.py, views_school.py
learning/      models.py (LessonProgress, QuizAttempt), services.py, views.py
billing/       models.py (Plan, Payment), services.py, middleware.py, views.py
templates/     base.html, public/, superadmin/, school/, student/
static/        css/style.css, css/app.css (from the demo), js/
tests/         conftest.py (factories), one test file per task
```

---

### Task 1: Project, users, schools and login

**Files:** Create `docker-compose.yml`, `Dockerfile`, `requirements.txt`, `pytest.ini`, `.env.example`, `.gitignore`, `config/*`, `accounts/*`, `schools/models.py`, `billing/models.py` (Plan), `templates/base.html`, `templates/public/login.html`, `static/css/*`, `tests/conftest.py`, `tests/test_auth.py`

**Interfaces, produces:**
- `User(AbstractUser)`: `role` in `superadmin|school_admin|teacher|student`, `school` FK null, `class_level` FK null, `local_username`. A student's `username` is stored as `"{school.code}/{local_username}"` in lower case, so names are unique per school.
- `School`: fields from spec section 4; `code` is lower-case, 4 to 12 letters/digits. `Plan`: `name, monthly_price, max_students, max_classes, max_subjects, is_custom`.
- `login_user(request, identifier: str, secret: str, school_code: str = "") -> User | None`
- Command `ensure_superadmin`: creates the super admin from `SUPERADMIN_EMAIL` and `SUPERADMIN_PASSWORD` in `.env`; if the account exists, its password is left alone. `must_change_password` on User is set when `DEBUG` is off, so the first live login asks for a new password.
- `@role_required(*roles)`: anonymous goes to login, wrong role gets 403.
- Factories in `conftest.py`: `make_school(**kw)`, `make_user(role, school=None, **kw)`.

- [ ] **Step 1: Write the failing tests**
```python
def test_same_student_username_in_two_schools(client): ...  # each logs in with own code + PIN and lands in own school
def test_wrong_school_code_is_refused(client): ...          # no session, message "Login details are not correct."
def test_sixth_failed_login_is_blocked(client): ...         # 5 failures in 15 min -> 6th refused even with the right PIN
def test_role_home(client): ...                             # superadmin /manage/, school_admin+teacher /school/, student /learn/
def test_student_cannot_open_manage(client): ...            # 403
def test_superadmin_logs_in_with_email(client): ...        # case-insensitive
def test_ensure_superadmin_twice_keeps_changed_password(): ...
```
- [ ] **Step 2:** `docker compose up -d db`, then `pytest tests/test_auth.py`. Expected: FAIL (modules missing).
- [ ] **Step 3: Implement** the models, login and role homes. Throttle: table `LoginFailure(key, created_at)`, 5 per username and 30 per IP in 15 minutes. A data migration seeds Classes 3 to 7, the demo's 8 subjects with icons, and the three plans.
- [ ] **Step 4:** `pytest tests/test_auth.py`. Expected: PASS. `python manage.py makemigrations --check`: "No changes detected".
- [ ] **Step 5: Commit** `feat: project, users, schools and login`

### Task 2: Library models and access rules

**Files:** Create `library/models.py`, `library/access.py`, `library/validators.py`, `tests/test_access.py`

**Interfaces, produces:**
- Models `Book, Lesson, LessonVideo, LessonPdf, Quiz, Question, Option, SchoolBook, LessonApproval` with the spec's fields. `owner_school` null means shared. `archived_at` on Book and Lesson.
- `visible_books(user) -> QuerySet[Book]`, `visible_lessons(user) -> QuerySet[Lesson]`, `visible_items(user, model) -> QuerySet` for `LessonVideo | LessonPdf | Quiz`
- `can_manage(user, book: Book) -> bool`: super admin; school admin of an assigned school; teacher whose TeachingAssignment matches its class and subject.
- `validate_pdf(file)`, `validate_image(file)` raise `ValidationError`.

- [ ] **Step 1: Write the failing tests**
```python
def test_unassigned_book_hidden_from_school(): ...
def test_private_items_only_for_owner_school(): ...      # video, pdf, quiz; schools A and B share the book
def test_student_sees_only_own_class_and_approved(): ...
def test_approval_by_school_a_does_not_open_lesson_in_b(): ...
def test_teacher_limited_to_assigned_class_and_subject(): ...
def test_licensed_pdf_without_owner_breaks_constraint(): ...   # IntegrityError
def test_archived_book_and_lesson_hidden(): ...
def test_renamed_exe_and_51mb_pdf_refused(): ...
```
- [ ] **Step 2:** `pytest tests/test_access.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** An approved lesson shows all its visible items; items a school adds later appear without a second approval.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5: Commit** `feat: library models and access rules`

### Task 3: Super admin, books and lessons

**Files:** Create `library/youtube.py`, `library/forms.py`, `library/views_admin.py`, `templates/superadmin/{base,books,book,lesson}.html`, `static/js/lesson-editor.js`, `tests/test_books_admin.py`, `tests/test_youtube.py`

**Interfaces, produces:**
- `parse_youtube_id(url: str) -> str | None`
- `create_lessons(book: Book, text: str) -> int`: one lesson per non-empty line; leading numbers such as `3.` or `3)` are removed; numbering continues after the last lesson.
- `duplicate_book(book: Book, edition: str) -> Book`: copies lessons, shared videos, shared PDFs and shared quizzes; never school-owned items.
- URLs `/manage/books/`, `/manage/books/<id>/`, `/manage/lessons/<id>/`
- `pdf_view(request, pk)` at `/files/pdf/<id>/`, using `visible_items`.

- [ ] **Step 1: Write the failing tests**
```python
@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s&list=PL1",
  "https://youtu.be/dQw4w9WgXcQ?si=x", "https://youtube.com/shorts/dQw4w9WgXcQ",
  "https://www.youtube.com/embed/dQw4w9WgXcQ", "https://m.youtube.com/live/dQw4w9WgXcQ"])
def test_youtube_forms(url): assert parse_youtube_id(url) == "dQw4w9WgXcQ"
def test_other_sites_refused(): ...          # vimeo, youtube.com.evil.com, javascript: -> None
def test_paste_chapter_list(): ...           # "1. Plants\n\n2) Water" -> 2 lessons "Plants", "Water"
def test_duplicate_skips_school_owned(): ...
def test_licensed_pdf_requires_school_in_form(client): ...  # field error, title kept
def test_pdf_view_other_school_404(client): ...
def test_question_needs_one_correct_of_2_to_4_options(client): ...
```
- [ ] **Step 2:** Run both files. Expected: FAIL.
- [ ] **Step 3: Implement.** Lesson editor: one page with Videos, PDFs and Quiz sections, saved with `fetch` and up/down reorder buttons. PDF audience select: "All schools" or one school. PDFs are sent inline with `X-Content-Type-Options: nosniff`; as an attachment only with `?download=1` and `can_download`.
- [ ] **Step 4:** Run both files. Expected: PASS.
- [ ] **Step 5: Commit** `feat: super admin books and lesson editor`

### Task 4: Super admin, schools and assignment

**Files:** Create `schools/forms.py`, `schools/views_admin.py`, `billing/services.py`, `templates/superadmin/{dashboard,schools,school}.html`, `tests/test_schools_admin.py`

**Interfaces, produces:**
- `create_school(data: dict, admin_username: str, admin_password: str) -> School`: Pilot by default, `paid_until` = today + 30 days.
- `assign_books(school, books) -> None` and `check_limits(school, *, add_students=0, books=()) -> None`, which raises `PlanLimitError(message)`.

- [ ] **Step 1: Write the failing tests**
```python
def test_create_school_starts_30_day_pilot(client): ...
def test_pilot_refuses_second_class_and_third_subject(): ...   # nothing assigned on failure
def test_school_plan_has_no_limits(): ...
def test_unassign_keeps_school_files_and_results(client): ...
def test_suspended_school_cannot_log_in(client): ...
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** The book picker is grouped by class with "Select all". The dashboard shows schools, students, plans ending within 7 days, pending payments and demo requests.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `feat: school management and book assignment`

### Task 5: School side, people and approval

**Files:** Create `schools/services.py`, `schools/views.py`, `library/views_school.py`, `templates/school/{base,overview,library,book,lesson,students,teachers,slips}.html`, `tests/test_school_side.py`

**Interfaces, produces:**
- `add_student(school, name, class_level, local_username="") -> tuple[User, str]`: returns the PIN; a blank username is made from the name, with a number if taken.
- `import_students(school, file) -> list[tuple[User, str]]`: columns `name,class,username`; all or nothing; `ImportError_(rows: list[tuple[int, str]])`.
- `reset_pin(student) -> str`, `approve_lessons(user, lessons) -> int`

PINs are stored hashed, so they are shown once, after adding, importing or resetting. "Print slips" for existing students resets their PINs and says so first.

- [ ] **Step 1: Write the failing tests**
```python
def test_csv_over_limit_imports_nothing(): ...        # 58 students + 5 rows on Pilot -> "2 places left", still 58
def test_csv_reports_bad_rows_with_line_numbers(): ...
def test_csv_from_excel_with_bom_and_urdu_names(): ...
def test_pin_is_six_digits_and_hashed(): ...
def test_approve_whole_book_then_student_sees_it(client): ...
def test_teacher_cannot_approve_other_subject(client): ...   # 404
def test_school_upload_is_always_owned_by_that_school(client): ...  # posted owner_school is ignored
def test_admin_cannot_reset_pin_of_other_school(client): ...  # 404
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Reuse Task 3's lesson editor; shared items are read-only here.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `feat: school people, approval and own content`

### Task 6: Student side, quizzes and progress

**Files:** Create `learning/*`, `templates/student/{base,home,subject,lesson,quiz,result,results}.html`, `static/js/lesson.js`, `tests/test_learning.py`; modify `templates/school/overview.html`

**Interfaces, produces:**
- `submit_quiz(student, quiz, answers: dict[int, int], token: UUID) -> QuizAttempt`: `token` is unique, so a repeat returns the first attempt. Raises `IncompleteQuiz(missing: list[int])`.
- `finish_lesson(student, lesson) -> bool`: False until every visible quiz is passed at 50% or more.
- `progress_percent(student) -> int` (0 when there are no approved lessons), `progress_label(pct) -> str`, `class_progress(school, class_level) -> list[dict]`

- [ ] **Step 1: Write the failing tests**
```python
def test_double_submit_saves_one_attempt(): ...
def test_incomplete_quiz_keeps_answers(client): ...
def test_option_from_other_question_refused(): ...
def test_quiz_page_does_not_contain_correct_answers(client): ...
def test_finish_needs_quiz_pass(): ...                # 49% no, 50% yes
def test_progress_labels(): ...                       # 80, 79, 60, 59
def test_unassigned_book_404_but_results_remain(client): ...
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Videos show a thumbnail and load the `youtube-nocookie.com` player on tap, to save mobile data. `lesson.js` uses the YouTube player API to record "video done" and to show "This video is unavailable right now."
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `feat: student lessons, quizzes and progress`

### Task 7: Plans, payments and expiry

**Files:** Create `billing/middleware.py`, `billing/views.py`, `billing/forms.py`, `templates/school/{billing,blocked}.html`, `templates/superadmin/{payments,plans}.html`, `tests/test_billing.py`; modify `billing/models.py` (Payment), `billing/services.py`

**Interfaces, produces:**
- `access_state(school, today=None) -> "active" | "grace" | "expired"`
- `approve_payment(payment, reviewer) -> None`, `reject_payment(payment, reviewer, reason) -> None`: lock the row; do nothing unless it is pending.
- `add_months(start: date, months: int) -> date`: 31 Jan + 1 = last day of February.

- [ ] **Step 1: Write the failing tests**
```python
def test_grace_boundaries(): ...   # paid_until today active, +1..+3 grace, +4 expired
def test_expired_blocks_staff_students_and_pdf_links(client): ...  # school_admin is sent to billing
def test_early_payment_extends_from_current_end(): ...
def test_late_payment_extends_from_today(): ...
def test_double_approval_extends_once(): ...
def test_receipt_visible_only_to_own_school_admin_and_superadmin(client): ...
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Payment instructions (bank, EasyPaisa, JazzCash) are text the super admin edits on the Plans page.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `feat: plans, payments and expiry`

### Task 8: Landing page and demo requests

**Files:** Create `schools/views_public.py`, `templates/public/landing.html`, `templates/superadmin/demo_requests.html`, `tests/test_public.py`

**Interfaces:** consumes `create_school`. Produces `/` and `/manage/demo-requests/`.

- [ ] **Step 1: Write the failing tests**
```python
def test_prices_and_library_come_from_database(client): ...
def test_library_never_shows_school_owned_books(client): ...
def test_demo_request_saved_and_bad_phone_explained(client): ...   # 03xxxxxxxxx or +92...
def test_hidden_field_filled_by_bot_is_dropped(client): ...
def test_approving_request_creates_pilot_school_once(client): ...
def test_oxford_disclaimer_present(client): ...
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement** from the demo's `index.html`, same sections and copy. Change only claims the app does not support: remove "resume button" and "Urdu-friendly labels"; "class code" becomes "school code".
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `feat: landing page and demo requests`

### Task 9: Demo data, full check and deployment guide

**Files:** Create `schools/management/commands/seed_demo.py`, `README.md`, `DEPLOY.md`, `CLAUDE.md`, `tests/test_seed.py`; modify `SPEC.md`, the spec

- [ ] **Step 1: Write the failing test** `test_seed_runs_twice_without_duplicates`: 1 demo school, the demo's Class 5 Science (4) and Mathematics (3) lessons, 2 quizzes, 6 students.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Passwords are generated and printed once. The command refuses to run when `DEBUG` is off unless `--force` is given. PDFs are small generated samples.
- [ ] **Step 4:** `pytest`: all pass. `python manage.py check --deploy` with production settings: no warnings.
- [ ] **Step 5: Browser check** as each role at 390 px and 1280 px, following the four success points in the spec. Fix what fails, adding a test for each fix.
- [ ] **Step 6: Write docs.** `DEPLOY.md` covers subdomain, nginx (55 MB body limit), `.env`, backups of database and uploads, and the VPS memory check. Update the spec, change log and index.
- [ ] **Step 7: Commit** `feat: demo data and docs`
