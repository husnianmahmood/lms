from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Course, Lesson, User, Enrollment, Quiz, Question, Option


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_staff",
        "is_active",
    )
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("username",)

    # Edit-user page: add a "LMS Role" section after the built-in sections
    fieldsets = UserAdmin.fieldsets + (
        ("LMS Role", {"fields": ("role",)}),
    )

    # Add-user page: same section, so role can be set at creation time
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("LMS Role", {"fields": ("role",)}),
    )


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "instructor", "is_published", "created_at")
    list_filter = ("is_published", "instructor")
    search_fields = ("title", "description")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order", "created_at")
    list_filter = ("course",)
    search_fields = ("title", "content")
    ordering = ("course", "order")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "course", "enrolled_at")
    list_filter = ("course",)
    search_fields = ("student__username", "course__title")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "is_published", "created_at")
    list_filter = ("is_published", "course")
    search_fields = ("title",)


class OptionInline(admin.TabularInline):
    model = Option
    extra = 4


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz", "order")
    list_filter = ("quiz",)
    inlines = [OptionInline]