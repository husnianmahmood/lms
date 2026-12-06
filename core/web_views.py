from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import RegisterForm
from django.contrib.auth.decorators import login_required

from .models import Course, Enrollment, Lesson, Quiz, User
from .views import can_read_lessons, visible_courses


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
    lessons = course.lessons.all() if can_read else []
    return render(
        request,
        "course_detail.html",
        {
            "course": course,
            "is_student": is_student,
            "is_enrolled": is_enrolled,
            "can_read": can_read,
            "lessons": lessons,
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
    return render(request, "lesson_detail.html", {"lesson": lesson, "course": course})