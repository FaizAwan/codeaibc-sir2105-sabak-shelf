import re

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator

from accounts.models import User
from library.validators import validate_image

from .models import ClassLevel, DemoRequest, School, TeachingAssignment

username_rule = RegexValidator(r"^[a-z0-9._@-]{3,60}$", "Use 3 to 60 letters, numbers, dots or dashes, without spaces.")


def clean_whatsapp(value):
    """Accept 03xx xxxxxxx or +92 3xx xxxxxxx and return +923xxxxxxxxx."""
    digits = re.sub(r"[\s()-]", "", value)
    match = re.fullmatch(r"(?:\+?92|0092|0)?(3\d{9})", digits)
    if not match:
        raise forms.ValidationError("Write a mobile number like 0300 1234567.")
    return "+92" + match[1]


class LowerCharField(forms.CharField):
    def to_python(self, value):
        return super().to_python(value).lower()


def new_username(value):
    if User.objects.filter(username=value).exists():
        raise forms.ValidationError("This username is taken. Please choose another.")


class SchoolForm(forms.ModelForm):
    logo = forms.FileField(required=False, validators=[validate_image], widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    class Meta:
        model = School
        fields = ["name", "code", "city", "whatsapp", "plan", "logo"]
        field_classes = {"code": LowerCharField}
        labels = {"code": "School code", "whatsapp": "WhatsApp number"}
        help_texts = {"code": "Students type this to log in. 4 to 12 letters or numbers."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plan"].empty_label = "Choose one"

    def clean_whatsapp(self):
        value = self.cleaned_data["whatsapp"]
        return clean_whatsapp(value) if value else ""


class SchoolEditForm(SchoolForm):
    class Meta(SchoolForm.Meta):
        fields = ["name", "city", "whatsapp", "plan", "status", "paid_until", "logo"]
        field_classes = {}
        widgets = {"paid_until": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"paid_until": "Paid until", "whatsapp": "WhatsApp number"}


class NewSchoolForm(SchoolForm):
    admin_username = LowerCharField(max_length=60, validators=[username_rule, new_username], label="School admin username")
    admin_password = forms.CharField(max_length=100, label="School admin password", validators=[validate_password],
                                     help_text="The school admin must change it at first login.")


class StudentForm(forms.Form):
    name = forms.CharField(max_length=150, label="Student name")
    class_level = forms.ModelChoiceField(ClassLevel.objects.all(), label="Class", empty_label=None)


class NewStudentForm(StudentForm):
    username = LowerCharField(
        max_length=40, required=False, label="Username (optional)", help_text="Leave empty and we make one from the name.",
        validators=[RegexValidator(r"^[a-z0-9._-]{2,40}$", "Use 2 to 40 letters, numbers, dots or dashes.")],
    )

    def __init__(self, *args, school, **kwargs):
        super().__init__(*args, **kwargs)
        self.school = school

    def clean_username(self):
        value = self.cleaned_data["username"]
        if value and self.school.users.filter(local_username=value).exists():
            raise forms.ValidationError("Another student already uses this username.")
        return value


class ImportForm(forms.Form):
    file = forms.FileField(label="CSV file", widget=forms.FileInput(attrs={"accept": ".csv,text/csv"}))


class TeacherForm(forms.Form):
    name = forms.CharField(max_length=150, label="Teacher name")
    teaching = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple, label="Classes and subjects")

    def __init__(self, *args, school, **kwargs):
        super().__init__(*args, **kwargs)
        pairs = {(b.class_level.number, b.subject.name): (f"{b.class_level_id}-{b.subject_id}", f"{b.class_level} {b.subject}")
                 for b in school.books.filter(archived_at=None).select_related("class_level", "subject")}
        self.fields["teaching"].choices = [pairs[k] for k in sorted(pairs)]

    def save_teaching(self, teacher):
        # Subjects without a book right now are not on the form, so leave them alone.
        shown = {value for value, _ in self.fields["teaching"].choices}
        for t in teacher.teaching.all():
            if f"{t.class_level_id}-{t.subject_id}" in shown:
                t.delete()
        TeachingAssignment.objects.bulk_create([
            TeachingAssignment(teacher=teacher, class_level_id=c, subject_id=s)
            for c, s in (pair.split("-") for pair in self.cleaned_data["teaching"])
        ])


class NewTeacherForm(TeacherForm):
    username = LowerCharField(max_length=60, validators=[username_rule, new_username], label="Username")
    password = forms.CharField(max_length=100, validators=[validate_password], label="First password",
                               help_text="The teacher must change it at first login.")
    field_order = ["name", "username", "password", "teaching"]


class DemoRequestForm(forms.ModelForm):
    class Meta:
        model = DemoRequest
        fields = ["school_name", "whatsapp", "classes"]

    classes = forms.ChoiceField(choices=DemoRequest.CLASSES)

    def clean_whatsapp(self):
        return clean_whatsapp(self.cleaned_data["whatsapp"])


# The super admin edits every school detail, including the school code
# students type to log in, so the edit form carries it too.
SchoolEditForm._meta.fields = [
    "name", "code", "city", "whatsapp", "plan", "status", "paid_until", "logo",
]
_school_edit_fields = dict(SchoolEditForm.base_fields)
_school_edit_fields["code"] = LowerCharField(
    max_length=12,
    label="School code",
    help_text="Students type this to log in. 4 to 12 letters or numbers.",
    validators=list(School._meta.get_field("code").validators),
)
SchoolEditForm.base_fields = {
    name: _school_edit_fields[name] for name in SchoolEditForm._meta.fields
}
del _school_edit_fields
