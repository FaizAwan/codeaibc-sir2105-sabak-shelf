from django.db import migrations


def delete_commander_school(apps, schema_editor):
    School = apps.get_model("schools", "School")
    target = School.objects.filter(name="Commander Public Higher Secondary School", code="74900")
    ids = list(target.values_list("pk", flat=True))
    if not ids:
        return
    for model in apps.get_models():
        if model is School:
            continue
        for field in model._meta.get_fields():
            if getattr(field, "concrete", False) and not getattr(field, "many_to_many", False) and getattr(field, "related_model", None) is School:
                model.objects.filter(**{field.attname + "__in": ids}).delete()
    target.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0006_delete_commander_school"),
        ("accounts", "0003_used_token"),
        ("library", "0002_stored_files"),
        ("billing", "0002_paymentinfo_payment"),
        ("learning", "0001_initial"),
    ]
    operations = [migrations.RunPython(delete_commander_school, migrations.RunPython.noop)]
