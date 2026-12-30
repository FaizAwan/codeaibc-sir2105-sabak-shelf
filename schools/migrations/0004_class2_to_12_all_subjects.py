"""Class 2 to 12 and the full subject list.

Before this, only Class 3 to 7 and eight subjects were seeded, so a book
(a class + subject shelf with its chapters) could not be made for the
other classes. This seeds every class from 2 to 12 and every common
school subject, so the super admin can add a book and its chapters for
any class and any subject. Existing rows are kept as they are.
"""

from django.db import migrations, models

SUBJECTS = [
    ("Urdu", "book"),
    ("English", "book"),
    ("Mathematics", "calc"),
    ("Science", "flask"),
    ("Physics", "flask"),
    ("Chemistry", "flask"),
    ("Biology", "flask"),
    ("Social Studies", "globe"),
    ("Pakistan Studies", "landmark"),
    ("History", "landmark"),
    ("Geography", "map"),
    ("Computer", "laptop"),
    ("Islamiat", "moon"),
    ("Civics", "landmark"),
    ("Economics", "calc"),
    ("Accounting", "calc"),
    ("Business Studies", "book"),
    ("Statistics", "calc"),
    ("Art", "book"),
    ("Physical Education", "book"),
    ("General Knowledge", "globe"),
    ("Home Economics", "book"),
]

DEMO_CLASSES = [
    ("Class 2 to 5", "Class 2 to 5"),
    ("Class 6 to 8", "Class 6 to 8"),
    ("Class 9 to 10", "Class 9 to 10"),
    ("Class 11 to 12", "Class 11 to 12"),
    ("Class 2 to 12", "Class 2 to 12 (all)"),
]


def seed(apps, schema_editor):
    ClassLevel = apps.get_model("schools", "ClassLevel")
    Subject = apps.get_model("schools", "Subject")
    for number in range(2, 13):
        ClassLevel.objects.get_or_create(number=number)
    for name, icon in SUBJECTS:
        Subject.objects.get_or_create(name=name, defaults={"icon": icon})


def unseed(apps, schema_editor):
    # Keep the classes and subjects; books may already use them.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0003_demorequest"),
    ]

    operations = [
        migrations.AlterField(
            model_name="demorequest",
            name="classes",
            field=models.CharField(choices=DEMO_CLASSES, max_length=40),
        ),
        migrations.RunPython(seed, unseed),
    ]
