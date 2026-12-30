from django import forms

from schools.models import ClassLevel, School, Subject

from .models import Book, Lesson, LessonPdf
from .validators import validate_image, validate_pdf
from .youtube import parse_youtube_id


class BookForm(forms.ModelForm):
    cover = forms.FileField(required=False, validators=[validate_image], label="Cover picture",
                            widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    class Meta:
        model = Book
        fields = ["title", "series", "edition", "publisher", "class_level", "subject", "cover", "owner_school"]
        labels = {"class_level": "Class", "owner_school": "Who can use this book"}
        help_texts = {"owner_school": "Choose one school only if no other school may ever use this book."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["owner_school"].queryset = School.objects.filter(archived_at=None)
        self.fields["class_level"].empty_label = self.fields["subject"].empty_label = "Choose one"
        self.fields["owner_school"].empty_label = "Any school I assign it to"


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ["number", "title", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class ClassForm(forms.ModelForm):
    class Meta:
        model = ClassLevel
        fields = ["number"]
        labels = {"number": "Class number"}


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name", "icon"]


class ItemForm(forms.Form):
    """Content added to a lesson. Only the super admin chooses who sees it; school staff always add for their own school."""

    def __init__(self, *args, user, lesson, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user.role == "superadmin":
            self.fields["audience"] = forms.ModelChoiceField(
                School.objects.filter(books=lesson.book), required=False, empty_label="All schools", label="Who can see it"
            )

    @property
    def owner(self):
        return self.cleaned_data.get("audience") if self.user.role == "superadmin" else self.user.school


class VideoForm(ItemForm):
    title = forms.CharField(max_length=200, label="Video title")
    url = forms.CharField(max_length=500, label="YouTube link",
                          widget=forms.TextInput(attrs={"inputmode": "url", "placeholder": "https://youtu.be/..."}))
    minutes = forms.IntegerField(min_value=1, max_value=600, required=False, label="Length in minutes (optional)")

    def clean_url(self):
        video = parse_youtube_id(self.cleaned_data["url"])
        if not video:
            raise forms.ValidationError("Paste a YouTube link, for example https://youtu.be/abc123XYZ_0")
        return video


class PdfForm(ItemForm):
    title = forms.CharField(max_length=200, label="PDF title")
    kind = forms.ChoiceField(choices=LessonPdf.Kind.choices, label="Type")
    file = forms.FileField(validators=[validate_pdf], label="PDF file (up to 50 MB)",
                           widget=forms.FileInput(attrs={"accept": "application/pdf"}))
    can_download = forms.BooleanField(required=False, initial=True, label="Show a download button")

    def clean(self):
        data = super().clean()
        needs_school = data.get("kind") == "licensed" and self.user.role == "superadmin"
        if needs_school and "audience" not in self.errors and not data.get("audience"):
            self.add_error("audience", "Choose the school that holds the licence. A licensed book cannot be shared with all schools.")
        return data


class QuestionForm(ItemForm):
    text = forms.CharField(max_length=500, label="Question")
    option1 = forms.CharField(max_length=300, required=False)
    option2 = forms.CharField(max_length=300, required=False)
    option3 = forms.CharField(max_length=300, required=False)
    option4 = forms.CharField(max_length=300, required=False)
    correct = forms.TypedChoiceField(choices=[(i, i) for i in range(1, 5)], coerce=int, required=False, empty_value=None)

    def clean(self):
        data = super().clean()
        texts = {i: data.get(f"option{i}", "") for i in range(1, 5)}
        filled = [i for i, t in texts.items() if t]
        if len(filled) < 2:
            raise forms.ValidationError("Please write at least 2 options.")
        if data.get("correct") not in filled:
            raise forms.ValidationError("Choose which option is correct.")
        data["options"] = [texts[i] for i in filled]
        data["correct_index"] = filled.index(data["correct"])
        return data

    def option_rows(self):
        chosen = str(self["correct"].value() or "")
        return [(i, self[f"option{i}"], chosen == str(i)) for i in range(1, 5)]
