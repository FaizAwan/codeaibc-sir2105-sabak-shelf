from django import forms

from library.validators import validate_image

from .models import Payment, PaymentInfo, Plan


class PaymentForm(forms.ModelForm):
    receipt = forms.FileField(validators=[validate_image], label="Photo or screenshot of the receipt",
                              widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    class Meta:
        model = Payment
        fields = ["plan", "months", "amount", "method", "receipt"]
        labels = {"amount": "Amount you paid (Rs)", "method": "Paid with"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plan"].queryset = Plan.objects.exclude(monthly_price=0, is_custom=False)
        self.fields["plan"].empty_label = None
        self.fields["method"].choices = [("", "Choose one"), *Payment.Method.choices]
        self.fields["plan"].label_from_instance = lambda p: f"{p}: price agreed with us" if p.is_custom else f"{p}: Rs {p.monthly_price:,} a month"


class PlanForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ["name", "monthly_price", "max_students", "max_classes", "max_subjects", "order", "is_custom"]
        labels = {"monthly_price": "Price per month (Rs)", "max_students": "Most students", "max_classes": "Most classes",
                  "max_subjects": "Most subjects", "order": "Position on the website", "is_custom": "Show \"Custom\" instead of a price"}
        help_texts = {"max_students": "Leave empty for no limit.", "max_classes": "Leave empty for no limit.", "max_subjects": "Leave empty for no limit.", "is_custom": ""}


class PaymentInfoForm(forms.ModelForm):
    class Meta:
        model = PaymentInfo
        fields = ["text"]
        labels = {"text": "Account numbers and steps"}
        widgets = {"text": forms.Textarea(attrs={"rows": 5})}
