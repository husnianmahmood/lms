from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import RegisterForm
from django.contrib.auth.decorators import login_required

from .models import Course, Enrollment, Quiz, User
from .views import visible_courses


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