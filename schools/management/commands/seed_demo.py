import io
import secrets

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw, ImageFont

from accounts.models import User
from billing.models import Plan
from billing.services import assign_books
from learning.services import finish_lesson
from library.models import Book, LessonPdf, LessonVideo
from library.services import approve_lessons, create_lessons, save_question
from schools.models import ClassLevel, School, Subject, TeachingAssignment
from schools.services import add_student, create_school

CHAPTERS = {
    "Science": ["Living things and their homes", "Plants make their own food", "Water, air and weather", "Simple machines around us"],
    "Mathematics": ["Place value to millions", "Adding decimals", "Area of rectangles"],
}
QUIZZES = {
    "Living things and their homes": [
        ("Which one is a living thing?", ["A rock", "A mango tree", "A river", "A cloud"], 1),
        ("What do all living things need to stay alive?", ["Money", "Food and water", "Plastic", "Sunscreen"], 1),
        ("Where does a fish make its home?", ["In a nest", "In water", "In a burrow", "On a leaf"], 1),
        ("A habitat is the place where a living thing...", ["Sleeps only once", "Lives and finds food", "Goes on holiday", "Is kept in a museum"], 1),
        ("Which animal lives in a burrow?", ["Rabbit", "Parrot", "Whale", "Butterfly"], 0),
    ],
    "Area of rectangles": [
        ("Area of a rectangle 5 cm by 3 cm is:", ["8 sq cm", "15 sq cm", "16 sq cm", "15 cm"], 1),
        ("Which unit fits area?", ["cm", "sq cm", "litres", "grams"], 1),
        ("A square with side 4 cm has area:", ["8 sq cm", "12 sq cm", "16 sq cm", "20 sq cm"], 2),
    ],
}
STUDENTS = [("Ayesha Khan", 5), ("Bilal Ahmed", 5), ("Fatima Noor", 5), ("Hamza Tariq", 5), ("Zainab Ali", 6), ("Usman Raza", 6)]
SAMPLE_VIDEO = "M7lc1UVf-VE"  # YouTube's own sample for its embedded player


def sample_pdf(title):
    page = Image.new("RGB", (827, 1169), "white")
    draw = ImageDraw.Draw(page)
    draw.text((80, 90), title, fill="#0f766e", font=ImageFont.load_default(36))
    draw.text((80, 160), "Sample notes. Replace this file with your own.", fill="#14213d", font=ImageFont.load_default(22))
    buf = io.BytesIO()
    page.save(buf, "PDF")
    return ContentFile(buf.getvalue(), "notes.pdf")


class Command(BaseCommand):
    help = "Add one demo school with two books, so every screen has something to show."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Allow this on a live server.")

    @transaction.atomic
    def handle(self, *args, force=False, **options):
        if not settings.DEBUG and not force:
            raise CommandError("This looks like a live server. Use --force if you really want demo data here.")
        if School.objects.filter(code="demo").exists():
            self.stdout.write("Already there: the demo school (code demo). Nothing was changed.")
            return
        five, books = ClassLevel.objects.get(number=5), []
        for name, chapters in CHAPTERS.items():
            book = Book.objects.create(title=f"Demo {name} 5", class_level=five, subject=Subject.objects.get(name=name))
            books.append(book)
            create_lessons(book, "\n".join(chapters))
            for lesson in book.lessons.all():
                LessonPdf.objects.create(lesson=lesson, title=f"Notes: {lesson.title}", file=sample_pdf(lesson.title))
                for text, options_, correct in QUIZZES.get(lesson.title, []):
                    save_question(lesson, None, text, options_, correct)
        LessonVideo.objects.create(lesson=books[0].lessons.first(), title="Sample video", youtube_id=SAMPLE_VIDEO)

        password = secrets.token_urlsafe(9)
        school = create_school(
            {"name": "Demo School", "code": "demo", "city": "Multan", "whatsapp": "", "plan": Plan.objects.get(name="School")}, "demo.admin", password
        )
        admin = school.users.get()
        teacher = User.objects.create_user(username="demo.teacher", password=password, first_name="Sana Malik", role="teacher", school=school)
        User.objects.filter(pk=admin.pk).update(must_change_password=False)
        assign_books(school, books)
        for book in books:
            TeachingAssignment.objects.create(teacher=teacher, class_level=five, subject=book.subject)
            approve_lessons(admin, book.lessons.all())
        self.stdout.write(f"Demo School added. These logins are shown only once.\n  demo.admin / {password}\n  demo.teacher / {password}")
        easy = [x for b in books for x in b.lessons.all() if x.title not in QUIZZES]
        for i, (name, number) in enumerate(STUDENTS):
            student, pin = add_student(school, name, ClassLevel.objects.get(number=number))
            if number == 5:
                for lesson in easy[: len(easy) - i]:
                    finish_lesson(student, lesson)
            self.stdout.write(f"  School code demo, {student.local_username} / {pin}")
