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
]