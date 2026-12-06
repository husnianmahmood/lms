from django.http import HttpResponse
from django.shortcuts import render


def landing_view(request):
    return render(request, "landing.html")


def coming_soon_view(request):
    # TEMPORARY: stands in for pages we have not built yet,
    # so the names used in base.html (login, register, ...) exist.
    return HttpResponse("This page is coming in a later step.")