from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Course, Lesson, Question, Quiz


User = get_user_model()


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("A user with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = "student"
        if commit:
            user.save()
        return user



class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ("title", "description", "is_published")
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ("title", "content", "order")
        widgets = {"content": forms.Textarea(attrs={"rows": 10})}

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.course = course

    def clean_order(self):
        order = self.cleaned_data["order"]
        clash = Lesson.objects.filter(course=self.course, order=order)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError(
                "Another lesson in this course already uses this order number."
            )
        return order
class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ("title", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class QuestionCreateForm(forms.Form):
    text = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))
    order = forms.IntegerField(min_value=0)
    option_1 = forms.CharField(max_length=300, required=False)
    option_2 = forms.CharField(max_length=300, required=False)
    option_3 = forms.CharField(max_length=300, required=False)
    option_4 = forms.CharField(max_length=300, required=False)
    correct = forms.ChoiceField(
        choices=[("1", "1"), ("2", "2"), ("3", "3"), ("4", "4")],
        required=False,
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, quiz=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.quiz = quiz

    def option_rows(self):
        return [(n, self["option_%d" % n]) for n in range(1, 5)]

    def clean(self):
        cleaned = super().clean()

        order = cleaned.get("order")
        if order is not None:
            if Question.objects.filter(quiz=self.quiz, order=order).exists():
                self.add_error("order", "Another question in this quiz already uses this order number.")

        filled = [n for n in range(1, 5) if cleaned.get("option_%d" % n)]
        if len(filled) < 2:
            self.add_error(None, "A question needs at least 2 options.")

        correct = cleaned.get("correct")
        if "correct" not in self.errors:
            if not correct:
                self.add_error("correct", "Choose which option is correct.")
            elif int(correct) not in filled:
                self.add_error("correct", "The correct answer must be one of the options you filled in.")
        return cleaned

    def get_options(self):
        correct = int(self.cleaned_data["correct"])
        return [
            (self.cleaned_data["option_%d" % n], n == correct)
            for n in range(1, 5)
            if self.cleaned_data["option_%d" % n]
        ]

class QuestionEditForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ("text", "order")
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}

    def clean_order(self):
        order = self.cleaned_data["order"]
        clash = Question.objects.filter(quiz_id=self.instance.quiz_id, order=order)
        clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError(
                "Another question in this quiz already uses this order number."
            )
        return order