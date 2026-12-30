from django.db import migrations

SUBJECTS = [
    ("English", "book"), ("Mathematics", "calc"), ("Science", "flask"), ("Social Studies", "globe"),
    ("Computer", "laptop"), ("Islamiat", "moon"), ("History", "landmark"), ("Geography", "map"),
]


def seed(apps, schema_editor):
    ClassLevel = apps.get_model("schools", "ClassLevel")
    Subject = apps.get_model("schools", "Subject")
    Plan = apps.get_model("billing", "Plan")
    for n in range(3, 8):
        ClassLevel.objects.get_or_create(number=n)
    for name, icon in SUBJECTS:
        Subject.objects.get_or_create(name=name, defaults={"icon": icon})
    Plan.objects.get_or_create(
        name="Pilot", defaults={"monthly_price": 0, "max_students": 60, "max_classes": 1, "max_subjects": 2, "order": 1}
    )
    Plan.objects.get_or_create(name="School", defaults={"monthly_price": 4999, "order": 2})
    Plan.objects.get_or_create(name="Campus", defaults={"is_custom": True, "order": 3})


class Migration(migrations.Migration):
    dependencies = [("schools", "0001_initial"), ("billing", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
