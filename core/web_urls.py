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
]