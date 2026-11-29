# from django.shortcuts import render
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from rest_framework.authtoken.models import Token
from .serializers import RegisterSerializer, LoginSerializer, UserSerializer

from .models import Course
from .permissions import CoursePermission
from .serializers import CourseSerializer
from django.db.models import Q
from django.shortcuts import get_object_or_404

# Create your views here.

@api_view(['GET'])
@permission_classes([AllowAny])
def status_view(request):
    return Response({"message": "LMS API is running.",
                     "status": "success"})

@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(
            {"message": "User registered successfully."},
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    serializer = LoginSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    user = serializer.validated_data["user"]
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key})


@api_view(['POST'])
def logout_view(request):
    request.auth.delete()
    return Response({"detail": "Logged out."})


@api_view(['GET'])
def me_view(request):
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


def visible_courses(user):
    if user.role == "admin":
        return Course.objects.all()
    if user.role == "instructor":
        return Course.objects.filter(Q(is_published=True) | Q(instructor=user))
    return Course.objects.filter(is_published=True)


@api_view(["GET", "POST"])
@permission_classes([CoursePermission])
def course_list_create_view(request):
    if request.method == "GET":
        courses = visible_courses(request.user)
        return Response(CourseSerializer(courses, many=True).data)

    serializer = CourseSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(instructor=request.user)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([CoursePermission])
def course_detail_view(request, pk):
    course = get_object_or_404(visible_courses(request.user), pk=pk)

    if not CoursePermission().has_object_permission(request, None, course):
        return Response(
            {"detail": "You do not have permission to perform this action."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "GET":
        return Response(CourseSerializer(course).data)

    if request.method == "DELETE":
        course.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = CourseSerializer(
        course, data=request.data, partial=(request.method == "PATCH")
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)