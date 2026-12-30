# SabakShelf SaaS v1

Status: **Approved** by owner 2026-12-20. Source design: https://studio.codeaibc.commandercity.org/sir2105/my-first-project/

## 1. Goal
Turn the static SabakShelf demo into a working multi-school SaaS. The super admin manages schools, books, lessons, YouTube videos and PDFs; each school uses its assigned books in a private space.

Success:
1. The super admin adds a book with lessons, videos and PDFs, and assigns it to two schools without typing it twice.
2. A student logs in on a phone, opens a lesson, watches the video, reads the PDF and takes the quiz.
3. School A cannot reach any School B data, even by editing URLs.
4. An expired school is blocked, and works again once a payment is approved.

## 2. Technology
- Python 3.12, Django 5.2 LTS, PostgreSQL 16, server-rendered templates with small plain JavaScript. No separate front-end framework.
- The current landing page and app styles (`style.css`, `app.css`) are reused.
- Docker Compose: `web` (gunicorn) and `db`. Uploads are kept in a private volume, never in a public folder.
- Tests: pytest-django against PostgreSQL.

## 3. Roles
| Role | Can do |
|---|---|
| Super admin | Everything: schools, plans, payments, shared library, assignments, PDFs for any school, demo requests |
| School admin | Own teachers, students and subject assignments; own PDFs; approve content; progress; upload payment receipts |
| Teacher | Assigned class + subject only: add PDFs, videos and quizzes, approve content, see progress |
| Student | Own class only: approved lessons, quizzes, own progress |

Login: the super admin uses an email address + password (first account set in `.env`, never in these files; a new password is required at first live login). School admins and teachers use username + password. Students log in with school code + username + PIN (6 digits), issued by the school. Failed logins are rate limited. Student usernames are unique within a school.

## 4. Data model
- **Plan**: name, monthly price, max students, max classes, max subjects (blank = unlimited).
- **School**: name, code (unique), city, WhatsApp, logo, plan, status (trial / active / suspended), paid_until.
- **User**: role, school (empty for super admin), class (students).
- **TeachingAssignment**: teacher, class, subject.
- **ClassLevel**, **Subject**: shared lists, starting with Classes 3 to 7 and the demo's subjects.
- **Book**: title, series, edition, publisher, cover, class, subject, owner school (empty = shared).
- **Lesson**: book, number, title, description.
- **LessonVideo**: lesson, title, YouTube ID, minutes, order, owner school (empty = shared).
- **LessonPdf**: lesson, title, kind (notes / worksheet / licensed book), file, size, can_download, owner school (empty = shared).
- **Quiz**, **Question**, **Option**: one quiz per lesson per owner (shared or school).
- **SchoolBook**: school + book = assignment.
- **LessonApproval**: school + lesson, approved by, date. Students see a lesson only once it is approved.
- **LessonProgress**: student + lesson: opened, video done, PDF opened, completed date.
- **QuizAttempt**: student, quiz, answers, score, date.
- **Payment**: school, plan, months, amount, method, receipt image, status, reviewed by, date.
- **DemoRequest**: school name, WhatsApp, classes, status.

## 5. Access rules
- One module (`library/access.py`) decides what a user may see; every view uses it. The school always comes from the logged-in user, never from the URL.
- Visible item = belongs to a book assigned to the user's school AND (shared OR owned by that school). Students also need own class + approved lesson.
- **A licensed book PDF must have an owner school.** This is enforced in the form and by a database constraint.
- PDFs are served only through a permission-checked view. Files are checked as real PDFs, 50 MB maximum. With can_download off, the PDF opens in the viewer without a download button; a determined user can still save it, and this is stated to the school.
- YouTube links are parsed to a video ID and shown with the youtube-nocookie player.

## 6. Screens
**Public:** landing page (library, plans and prices from the database), demo request form, login.

**Super admin:**
- Dashboard: schools, students, expiring plans, pending payments and demo requests.
- Schools: add, edit, suspend, assign books, create the school admin, upload PDFs for that school.
- Books: list by class and subject; add a book; paste a chapter list (one per line) to create all lessons at once; duplicate for a new edition.
- Lesson editor: on one page, add/reorder videos (paste link, see preview), PDFs (choose "All schools" or one school) and quiz questions.
- Payments, plans and demo requests (approving a request creates the school on Pilot).

**School admin and teacher:** overview, library with approve buttons (one lesson or whole book), students (add, CSV import, reset PIN, printable login slips), teachers, progress, billing.

**Student:** subjects, lessons, lesson page (video, PDFs, quiz, "Mark as finished"), my results.

## 7. Plans
- Seeded from the site: Pilot Rs 0 for 30 days (1 class, 2 subjects, 60 students), School Rs 4,999/month, Campus custom.
- Plan limits are checked when students are added and books assigned.
- The school uploads a receipt; on approval, paid_until is extended from today or from the current end date, whichever is later.
- After paid_until there are 3 grace days with a notice. Then students and teachers are blocked and the school admin sees only billing. Nothing is deleted.

## 8. Progress
Lesson finished = the student marked it finished, and passed the quiz (50% or more) if the lesson has one. Progress % = finished lessons / approved lessons of the student's class. The demo's labels stay: 80+ On track, 60+ Keep going, below 60 Needs help. Quizzes are marked on the server; the best score is shown.

## 9. Errors
Forms keep typed values and show the problem beside the field. Content belonging to another school returns 404. Removed or private YouTube videos show a short "video unavailable" message. Deleting a book, lesson or school archives it.

## 10. Testing
Written test-first: access rules (each role, cross-school URLs, licensed PDF), plan limits and expiry, payment extension, quiz marking, progress, YouTube parsing, PDF validation, CSV import. Then a browser check of each role on desktop and phone widths.

## 11. Build order
1. Project, login, schools, roles, access rules
2. Library: books, lessons, videos, PDFs, assignment
3. School side: teachers, students, approval
4. Student side: lessons, quizzes, progress
5. Plans, payments, demo requests, landing page
6. Demo data, Docker, full check, deployment guide

## 12. Decisions
- Option A chosen by the owner (2026-12-20): shared books and videos; licensed PDFs per school.
- Django over FastAPI: logins, security, forms and migrations are built in.
- No Oxford content is shipped. Demo data uses the demo's own chapter titles; the "not affiliated with Oxford University Press" line stays.
- Payments by receipt upload, like PaakiShop. No link to PaakiShop's code or database.
- Deployment to the VPS is a separate step that needs the owner's go-ahead and a subdomain; memory on that VPS is tight and must be checked first.

## 13. Out of scope for v1
Parent logins, card payments, native apps, custom domains, school colours (logo only), WhatsApp messages, AI-made content, saving the video position.

## Change log
- 2026-12-20: first draft.
- 2026-12-20: approved by owner, no changes.
- 2026-12-20: super admin logs in by email, account created from `.env` (owner request).
- 2026-12-20: built. Differences from the first text: one shared lesson editor at `/edit/lesson/<id>/`; PDFs open in our own viewer (bundled pdf.js); staff also see each student's opened lessons and quiz results; the super admin can add classes, subjects and plans; website claims the app does not support were reworded. Verified with the automated tests on PostgreSQL 16, a browser run of every role at 390 and 1280 px, and the production container.
- 2026-12-20: independent review, then fixes. Uploaded pictures can no longer run as a web page; scanned PDFs (JPEG 2000, JBIG2, CCITT) display; forms sent twice save once; strange input is explained instead of crashing. **Changed decision:** login limits were 5 per user and 30 per address in 15 minutes. One school shares one address, so they are now 5 for one account from one address, 20 for a student account and 100 for a staff account from all addresses, and 300 per address. A new PIN or password ends the wait.
