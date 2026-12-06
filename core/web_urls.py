from django.urls import path

from . import web_views

app_name = "web"

urlpatterns = [
    path("", web_views.landing_view, name="landing"),
    path("login/", web_views.login_view, name="login"),
    path("register/", web_views.register_view, name="register"),
    path("logout/", web_views.logout_view, name="logout"),
    path("dashboard/", web_views.dashboard_view, name="dashboard"),
    path("courses/", web_views.course_list_view, name="course_list"),
    path("courses/<int:pk>/", web_views.course_detail_view, name="course_detail"),
    path("courses/<int:pk>/enroll/", web_views.course_enroll_view, name="course_enroll"),
    path("courses/<int:pk>/unenroll/", web_views.course_unenroll_view, name="course_unenroll"),
    path("lessons/<int:pk>/", web_views.lesson_detail_view, name="lesson_detail"),
    path("quizzes/<int:pk>/", web_views.quiz_take_view, name="quiz_take"),
    path("quizzes/<int:pk>/result/", web_views.quiz_result_view, name="quiz_result"),
    path("manage/courses/new/", web_views.course_create_view, name="course_create"),
    path("manage/courses/<int:pk>/edit/", web_views.course_edit_view, name="course_edit"),
    path("manage/courses/<int:pk>/delete/", web_views.course_delete_view, name="course_delete"),
    path("manage/courses/<int:course_pk>/lessons/new/", web_views.lesson_create_view, name="lesson_create"),
    path("manage/lessons/<int:pk>/edit/", web_views.lesson_edit_view, name="lesson_edit"),
    path("manage/lessons/<int:pk>/delete/", web_views.lesson_delete_view, name="lesson_delete"),
]