from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from django.db import IntegrityError, transaction

from .models import Attempt, Course, Enrollment, Lesson, Option, Question, Quiz, User

from .serializers import SubmitAttemptSerializer, attempt_result_data

from .views import (
    can_manage_quizzes,
    can_read_lessons,
    get_visible_quiz,
    visible_courses,
)

from .forms import (
    CourseForm,
    LessonForm,
    QuestionCreateForm,
    QuestionEditForm,
    QuizForm,
    RegisterForm,
)



def can_edit_course(user, course):
    # Same write rule as CoursePermission: admin, or the owning instructor.
    if user.role == "admin":
        return True
    return user.role == "instructor" and course.instructor_id == user.id


def landing_view(request):
    return render(request, "landing.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        messages.success(request, "Welcome back, " + request.user.username + "!")
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}
        ):
            return redirect(next_url)
        return redirect("web:dashboard")

    return render(request, "login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("web:landing")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Account created. Welcome, " + user.username + "!")
        return redirect("web:dashboard")

    return render(request, "register.html", {"form": form})


@login_required
def dashboard_view(request):
    user = request.user
    context = {}

    if user.role == "student":
        context["enrollments"] = (
            Enrollment.objects.filter(student=user)
            .select_related("course")
            .order_by("-enrolled_at")
        )
    elif user.role == "instructor":
        context["courses"] = visible_courses(user).filter(instructor=user)
    else:
        context["stats"] = {
            "students": User.objects.filter(role="student").count(),
            "instructors": User.objects.filter(role="instructor").count(),
            "courses": Course.objects.count(),
            "published": Course.objects.filter(is_published=True).count(),
            "enrollments": Enrollment.objects.count(),
            "quizzes": Quiz.objects.count(),
        }

    return render(request, "dashboard.html", context)



@login_required
def course_list_view(request):
    courses = visible_courses(request.user).select_related("instructor")
    enrolled_ids = set()
    if request.user.role == "student":
        enrolled_ids = set(
            Enrollment.objects.filter(student=request.user)
            .values_list("course_id", flat=True)
        )
    return render(
        request,
        "course_list.html",
        {"courses": courses, "enrolled_ids": enrolled_ids},
    )

@login_required
def course_detail_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    is_student = request.user.role == "student"
    is_enrolled = is_student and Enrollment.objects.filter(
        student=request.user, course=course
    ).exists()
    can_read = can_read_lessons(request.user, course)
    can_edit = can_edit_course(request.user, course)
    lessons = course.lessons.all() if can_read else []

    quizzes = []
    taken_ids = set()
    if can_read:
        if can_manage_quizzes(request.user, course):
            quizzes = course.quizzes.all()
        else:
            quizzes = course.quizzes.filter(is_published=True)
        if is_student:
            taken_ids = set(
                Attempt.objects.filter(student=request.user, quiz__course=course)
                .values_list("quiz_id", flat=True)
            )

    return render(
        request,
        "course_detail.html",
        {
            "course": course,
            "is_student": is_student,
            "is_enrolled": is_enrolled,
            "can_read": can_read,
            "lessons": lessons,
            "quizzes": quizzes,
            "taken_ids": taken_ids,
            "can_edit": can_edit,
        },
    )


@login_required
@require_POST
def course_enroll_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    if request.user.role != "student":
        raise PermissionDenied("Only students can enroll in courses.")
    _, created = Enrollment.objects.get_or_create(
        student=request.user, course=course
    )
    if created:
        messages.success(request, "You are now enrolled in " + course.title + ".")
    else:
        messages.info(request, "You are already enrolled in this course.")
    return redirect("web:course_detail", pk=course.pk)


@login_required
@require_POST
def course_unenroll_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    if request.user.role != "student":
        raise PermissionDenied("Only students can unenroll from courses.")
    deleted, _ = Enrollment.objects.filter(
        student=request.user, course=course
    ).delete()
    if deleted:
        messages.success(request, "You have left " + course.title + ".")
    else:
        messages.info(request, "You were not enrolled in this course.")
    return redirect("web:course_detail", pk=course.pk)

@login_required
def lesson_detail_view(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    course = get_object_or_404(visible_courses(request.user), pk=lesson.course_id)
    if not can_read_lessons(request.user, course):
        raise PermissionDenied("Enroll in this course to read its lessons.")
    return render(request, "lesson_detail.html", {
            "lesson": lesson,
            "course": course,
            "can_edit": can_edit_course(request.user, course),
        },)



def _flatten_errors(errors):
    """Turn DRF's nested error structure into a flat list of strings."""
    found = []
    if isinstance(errors, dict):
        for value in errors.values():
            found.extend(_flatten_errors(value))
    elif isinstance(errors, (list, tuple)):
        for item in errors:
            found.extend(_flatten_errors(item))
    else:
        found.append(str(errors))
    return found


@login_required
def quiz_take_view(request, pk):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    questions = list(quiz.questions.prefetch_related("options"))
    is_student = request.user.role == "student"

    # Owners, admins and other instructors only look at the quiz.
    if not is_student:
        if request.method == "POST":
            raise PermissionDenied("Only students can take quizzes.")
        return render(
            request,
            "quiz_take.html",
            {
                "quiz": quiz,
                "course": course,
                "questions": questions,
                "can_manage": can_manage,
                "is_student": False,
            },
        )

    if not can_read_lessons(request.user, course):
        raise PermissionDenied("Enroll in this course to take its quizzes.")

    if Attempt.objects.filter(student=request.user, quiz=quiz).exists():
        if request.method == "POST":
            messages.info(request, "You have already taken this quiz.")
        return redirect("web:quiz_result", pk=quiz.pk)

    errors = []
    selected = {}
    submitted = request.method == "POST"
    if submitted:
        answers = []
        for question in questions:
            value = request.POST.get("q_" + str(question.id), "")
            if value.isdigit():
                selected[question.id] = int(value)
                answers.append({"question": question.id, "option": int(value)})

        serializer = SubmitAttemptSerializer(
            data={"answers": answers}, context={"quiz": quiz}
        )
        if serializer.is_valid():
            try:
                serializer.save_attempt(request.user)
            except IntegrityError:
                messages.info(request, "You have already taken this quiz.")
            else:
                messages.success(request, "Quiz submitted. Here is your result.")
            return redirect("web:quiz_result", pk=quiz.pk)
        errors = _flatten_errors(serializer.errors)

    for question in questions:
        question.chosen = selected.get(question.id)

    return render(
        request,
        "quiz_take.html",
        {
            "quiz": quiz,
            "course": course,
            "questions": questions,
            "is_student": True,
            "errors": errors,
            "submitted": submitted,
        },
    )


@login_required
def quiz_result_view(request, pk):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    if request.user.role != "student":
        raise PermissionDenied("Only students have quiz results.")
    attempt = Attempt.objects.filter(student=request.user, quiz=quiz).first()
    if attempt is None:
        messages.info(request, "You have not taken this quiz yet.")
        return redirect("web:quiz_take", pk=quiz.pk)
    return render(
        request,
        "quiz_result.html",
        {"quiz": quiz, "course": course, "result": attempt_result_data(attempt)},
    )



@login_required
def course_create_view(request):
    if request.user.role not in ("admin", "instructor"):
        raise PermissionDenied("Only instructors and admins can create courses.")
    form = CourseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        course = form.save(commit=False)
        course.instructor = request.user
        course.save()
        messages.success(request, "Course created.")
        return redirect("web:course_detail", pk=course.pk)
    return render(request, "course_form.html", {"form": form, "course": None})


@login_required
def course_edit_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to edit this course.")
    form = CourseForm(request.POST or None, instance=course)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Course updated.")
        return redirect("web:course_detail", pk=course.pk)
    return render(request, "course_form.html", {"form": form, "course": course})


@login_required
def course_delete_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to delete this course.")
    if request.method == "POST":
        title = course.title
        course.delete()
        messages.success(request, "Course deleted: " + title + ".")
        return redirect("web:course_list")
    return render(
        request,
        "course_confirm_delete.html",
        {
            "course": course,
            "lessons_count": course.lessons.count(),
            "quizzes_count": course.quizzes.count(),
            "enrollments_count": Enrollment.objects.filter(course=course).count(),
        },
    )


@login_required
def lesson_create_view(request, course_pk):
    course = get_object_or_404(visible_courses(request.user), pk=course_pk)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to add lessons to this course.")

    last = course.lessons.order_by("-order").first()
    initial = {"order": (last.order + 1) if last else 1}
    form = LessonForm(request.POST or None, course=course, initial=initial)
    if request.method == "POST" and form.is_valid():
        lesson = form.save(commit=False)
        lesson.course = course
        try:
            lesson.save()
        except IntegrityError:
            form.add_error("order", "Another lesson in this course already uses this order number.")
        else:
            messages.success(request, "Lesson added.")
            return redirect("web:course_detail", pk=course.pk)
    return render(request, "lesson_form.html", {"form": form, "course": course, "lesson": None})


@login_required
def lesson_edit_view(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    course = get_object_or_404(visible_courses(request.user), pk=lesson.course_id)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to edit this lesson.")

    form = LessonForm(request.POST or None, instance=lesson, course=course)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError:
            form.add_error("order", "Another lesson in this course already uses this order number.")
        else:
            messages.success(request, "Lesson updated.")
            return redirect("web:lesson_detail", pk=lesson.pk)
    return render(request, "lesson_form.html", {"form": form, "course": course, "lesson": lesson})


@login_required
def lesson_delete_view(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    course = get_object_or_404(visible_courses(request.user), pk=lesson.course_id)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to delete this lesson.")

    if request.method == "POST":
        title = lesson.title
        lesson.delete()
        messages.success(request, "Lesson deleted: " + title + ".")
        return redirect("web:course_detail", pk=course.pk)
    return render(request, "lesson_confirm_delete.html", {"lesson": lesson, "course": course})


@login_required
def quiz_create_view(request, course_pk):
    course = get_object_or_404(visible_courses(request.user), pk=course_pk)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to add quizzes to this course.")

    form = QuizForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        quiz = form.save(commit=False)
        quiz.course = course
        quiz.save()
        messages.success(request, "Quiz created. It is a draft until you publish it.")
        return redirect("web:quiz_take", pk=quiz.pk)
    return render(request, "quiz_form.html", {"form": form, "course": course, "quiz": None})



@login_required
def quiz_edit_view(request, pk):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    if not can_manage:
        raise PermissionDenied("You do not have permission to edit this quiz.")

    form = QuizForm(request.POST or None, instance=quiz)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz updated.")
        return redirect("web:quiz_take", pk=quiz.pk)
    return render(request, "quiz_form.html", {"form": form, "course": course, "quiz": quiz})


@login_required
def quiz_delete_view(request, pk):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    if not can_manage:
        raise PermissionDenied("You do not have permission to delete this quiz.")

    if request.method == "POST":
        title = quiz.title
        quiz.delete()
        messages.success(request, "Quiz deleted: " + title + ".")
        return redirect("web:course_detail", pk=course.pk)
    return render(
        request,
        "quiz_confirm_delete.html",
        {"quiz": quiz, "course": course, "attempt_count": quiz.attempts.count()},
    )



@login_required
def question_create_view(request, quiz_pk):
    quiz, course, can_manage = get_visible_quiz(request.user, quiz_pk)
    if not can_manage:
        raise PermissionDenied("You do not have permission to add questions to this quiz.")

    last = quiz.questions.order_by("-order").first()
    initial = {"order": (last.order + 1) if last else 1}
    form = QuestionCreateForm(request.POST or None, quiz=quiz, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                question = Question.objects.create(
                    quiz=quiz,
                    text=form.cleaned_data["text"],
                    order=form.cleaned_data["order"],
                )
                Option.objects.bulk_create(
                    [Option(question=question, text=t, is_correct=c) for t, c in form.get_options()]
                )
        except IntegrityError:
            form.add_error("order", "Another question in this quiz already uses this order number.")
        else:
            messages.success(request, "Question added.")
            return redirect("web:quiz_take", pk=quiz.pk)
    return render(request, "question_form.html", {"form": form, "quiz": quiz, "course": course})





@login_required
def question_edit_view(request, pk):
    question = get_object_or_404(Question, pk=pk)
    quiz, course, can_manage = get_visible_quiz(request.user, question.quiz_id)
    if not can_manage:
        raise PermissionDenied("You do not have permission to edit this question.")

    form = QuestionEditForm(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError:
            form.add_error("order", "Another question in this quiz already uses this order number.")
        else:
            messages.success(request, "Question updated.")
            return redirect("web:quiz_take", pk=quiz.pk)
    return render(
        request,
        "question_edit_form.html",
        {
            "form": form,
            "question": question,
            "quiz": quiz,
            "course": course,
            "options": question.options.all(),
        },
    )


@login_required
def question_delete_view(request, pk):
    question = get_object_or_404(Question, pk=pk)
    quiz, course, can_manage = get_visible_quiz(request.user, question.quiz_id)
    if not can_manage:
        raise PermissionDenied("You do not have permission to delete this question.")

    if request.method == "POST":
        question.delete()
        messages.success(request, "Question deleted.")
        return redirect("web:quiz_take", pk=quiz.pk)
    return render(
        request,
        "question_confirm_delete.html",
        {
            "question": question,
            "quiz": quiz,
            "course": course,
            "answer_count": question.answers.count(),
        },
    )




@login_required
@require_POST
def course_set_published_view(request, pk, publish):
    course = get_object_or_404(visible_courses(request.user), pk=pk)
    if not can_edit_course(request.user, course):
        raise PermissionDenied("You do not have permission to change this course.")

    course.is_published = publish
    course.save(update_fields=["is_published"])
    messages.success(request, "Course published." if publish else "Course unpublished.")
    return redirect("web:course_detail", pk=course.pk)


@login_required
@require_POST
def quiz_set_published_view(request, pk, publish):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    if not can_manage:
        raise PermissionDenied("You do not have permission to change this quiz.")

    quiz.is_published = publish
    quiz.save(update_fields=["is_published"])
    messages.success(request, "Quiz published." if publish else "Quiz unpublished.")
    return redirect("web:quiz_take", pk=quiz.pk)


@login_required
def quiz_attempts_view(request, pk):
    quiz, course, can_manage = get_visible_quiz(request.user, pk)
    if not can_manage:
        raise PermissionDenied("You do not have permission to view attempts.")

    attempts = quiz.attempts.select_related("student")
    return render(
        request,
        "quiz_attempts.html",
        {"quiz": quiz, "course": course, "attempts": attempts},
    )