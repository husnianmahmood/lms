from rest_framework.permissions import BasePermission, SAFE_METHODS


class CoursePermission(BasePermission):
    """
    - Must be logged in.
    - Read (GET/HEAD/OPTIONS): any role.
    - Create: admin or instructor.
    - Update/delete: admin, or the instructor who owns the course.
    """

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.role in ("admin", "instructor")

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if user.role == "admin":
            return True
        return user.role == "instructor" and obj.instructor_id == user.id