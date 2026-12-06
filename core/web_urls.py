from django.urls import path

from . import web_views

app_name = "web"

urlpatterns = [
    path("", web_views.landing_view, name="landing"),
    path("login/", web_views.coming_soon_view, name="login"),
    path("register/", web_views.coming_soon_view, name="register"),
    path("logout/", web_views.coming_soon_view, name="logout"),
    path("dashboard/", web_views.coming_soon_view, name="dashboard"),
]