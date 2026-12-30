from django.db import migrations, models


def delete_demo_school(apps, schema_editor):
    School = apps.get_model("schools", "School")
    # Confirmed on the live shelf: exactly this school is to be removed.
    # Commander Public Higher Secondary School and every other school stay.
    demo = School.objects.filter(name="Demo School", city="Multan")
    demo_ids = list(demo.values_list("pk", flat=True))
    if not demo_ids:
        return
    # Some relations to School are PROTECT (e.g. its users), so remove rows
    # that belong only to Demo School first, then the school itself.
    for model in apps.get_models():
        if model is School:
            continue
        for field in model._meta.get_fields():
            if (
                getattr(field, "concrete", False)
                and not getattr(field, "many_to_many", False)
                and getattr(field, "related_model", None) is School
            ):
                model.objects.filter(**{field.attname + "__in": demo_ids}).delete()
    demo.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0004_class2_to_12_all_subjects"),
        ("accounts", "0003_used_token"),
        ("library", "0002_stored_files"),
        ("billing", "0002_paymentinfo_payment"),
        ("learning", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PasswordResetRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("username_or_email", models.CharField(max_length=150)),
                ("school_name", models.CharField(blank=True, max_length=150)),
                ("contact", models.CharField(help_text="WhatsApp number or email to reply on", max_length=150)),
                ("note", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("new", "New"), ("done", "Password reset"), ("closed", "Closed")], default="new", max_length=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("handled_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.RunPython(delete_demo_school, migrations.RunPython.noop),
    ]
