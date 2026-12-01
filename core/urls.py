from django.urls import path
from . import views

urlpatterns = [
    path('status/', views.status_view, name='status'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('me/', views.me_view, name='me'),
    path("courses/", views.course_list_create_view, name="course-list"),
    path("courses/<int:pk>/", views.course_detail_view, name="course-detail"),
    path("courses/<int:course_id>/lessons/", views.lesson_list_create_view, name="lesson-list-create"),
    path("lessons/<int:pk>/", views.lesson_detail_view, name="lesson-detail"),
    path("courses/<int:course_id>/enroll/", views.course_enroll_view, name="course-enroll"),
    path("enrollments/", views.enrollment_list_view, name="enrollment-list"),
    path("courses/<int:course_id>/quizzes/", views.quiz_list_create_view),
    path("quizzes/<int:pk>/", views.quiz_detail_view),
    path("quizzes/<int:quiz_id>/questions/", views.question_create_view),
    path("questions/<int:pk>/", views.question_detail_view),
    path("quizzes/<int:pk>/submit/", views.quiz_submit_view),
    path("quizzes/<int:pk>/result/", views.quiz_result_view),
    path("quizzes/<int:pk>/attempts/", views.quiz_attempts_view),
]