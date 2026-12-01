from core.models import Enrollment

from .base import BaseAPITestCase

ONLY_STUDENTS = "Only students can enroll in courses."
ALREADY_ENROLLED = "You are already enrolled in this course."
NOT_ENROLLED = "You are not enrolled in this course."
LIST_URL = "/api/enrollments/"


def enroll_url(course_id):
    return f"/api/courses/{course_id}/enroll/"


class EnrollTests(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.course = cls.make_course(cls.owner, "Published", True)
        cls.draft = cls.make_course(cls.owner, "Draft", False)

    def test_student_can_enroll(self):
        self.login_as(self.student)
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["student"], self.student.id)
        self.assertEqual(response.data["course"], self.course.id)
        self.assertTrue(
            Enrollment.objects.filter(student=self.student, course=self.course).exists()
        )

    def test_duplicate_enroll_is_rejected(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        self.login_as(self.student)
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], ALREADY_ENROLLED)
        self.assertEqual(Enrollment.objects.count(), 1)

    def test_student_can_unenroll(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        self.login_as(self.student)
        response = self.client.delete(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_unenroll_when_not_enrolled_is_404(self):
        self.login_as(self.student)
        response = self.client.delete(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["detail"], NOT_ENROLLED)

    def test_can_enroll_again_after_unenrolling(self):
        self.login_as(self.student)
        self.assertEqual(self.client.post(enroll_url(self.course.id)).status_code, 201)
        self.assertEqual(self.client.delete(enroll_url(self.course.id)).status_code, 204)
        self.assertEqual(self.client.post(enroll_url(self.course.id)).status_code, 201)

    def test_student_id_in_body_is_ignored(self):
        self.login_as(self.student)
        response = self.client.post(
            enroll_url(self.course.id), {"student": self.other_student.id}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["student"], self.student.id)
        self.assertFalse(Enrollment.objects.filter(student=self.other_student).exists())

    def test_unenroll_only_removes_own_enrollment(self):
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.login_as(self.student)
        self.client.post(enroll_url(self.course.id))
        self.client.delete(enroll_url(self.course.id))
        self.assertTrue(
            Enrollment.objects.filter(student=self.other_student, course=self.course).exists()
        )
        self.assertFalse(
            Enrollment.objects.filter(student=self.student, course=self.course).exists()
        )

    def test_admin_cannot_enroll(self):
        self.login_as(self.admin)
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS)

    def test_owner_instructor_cannot_enroll(self):
        self.login_as(self.owner)
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS)

    def test_other_instructor_cannot_enroll(self):
        self.login_as(self.other_instructor)
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS)

    def test_student_gets_404_on_draft_course(self):
        self.login_as(self.student)
        response = self.client.post(enroll_url(self.draft.id))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_other_instructor_gets_404_on_draft_course(self):
        self.login_as(self.other_instructor)
        response = self.client.post(enroll_url(self.draft.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_gets_403_on_own_draft_course(self):
        self.login_as(self.owner)
        response = self.client.post(enroll_url(self.draft.id))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403_on_draft_course(self):
        self.login_as(self.admin)
        response = self.client.post(enroll_url(self.draft.id))
        self.assertEqual(response.status_code, 403)

    def test_missing_course_is_404(self):
        self.login_as(self.student)
        response = self.client.post(enroll_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_enroll_requires_token(self):
        response = self.client.post(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 401)

    def test_unenroll_requires_token(self):
        response = self.client.delete(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 401)

    def test_get_is_not_allowed(self):
        self.login_as(self.student)
        response = self.client.get(enroll_url(self.course.id))
        self.assertEqual(response.status_code, 405)


class EnrollmentListTests(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.pub = cls.make_course(cls.owner, "Pub", True)
        cls.pub2 = cls.make_course(cls.other_instructor, "Pub2", True)
        Enrollment.objects.create(student=cls.student, course=cls.pub)
        Enrollment.objects.create(student=cls.other_student, course=cls.pub)
        Enrollment.objects.create(student=cls.student, course=cls.pub2)

    def rows(self, response):
        return {(e["student"], e["course"]) for e in response.data}

    def test_list_requires_token(self):
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 401)

    def test_student_sees_only_own_enrollments(self):
        self.login_as(self.student)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.rows(response),
            {(self.student.id, self.pub.id), (self.student.id, self.pub2.id)},
        )

    def test_other_student_sees_only_own_enrollments(self):
        self.login_as(self.other_student)
        response = self.client.get(LIST_URL)
        self.assertEqual(self.rows(response), {(self.other_student.id, self.pub.id)})

    def test_student_without_enrollments_gets_empty_list(self):
        Enrollment.objects.filter(student=self.other_student).delete()
        self.login_as(self.other_student)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_instructor_sees_enrollments_in_own_courses(self):
        self.login_as(self.owner)
        response = self.client.get(LIST_URL)
        self.assertEqual(
            self.rows(response),
            {(self.student.id, self.pub.id), (self.other_student.id, self.pub.id)},
        )

    def test_other_instructor_sees_only_own_course_enrollments(self):
        self.login_as(self.other_instructor)
        response = self.client.get(LIST_URL)
        self.assertEqual(self.rows(response), {(self.student.id, self.pub2.id)})

    def test_admin_sees_all_enrollments(self):
        self.login_as(self.admin)
        response = self.client.get(LIST_URL)
        self.assertEqual(len(response.data), 3)

    def test_response_shape(self):
        self.login_as(self.student)
        response = self.client.get(LIST_URL)
        self.assertEqual(
            set(response.data[0].keys()), {"id", "student", "course", "enrolled_at"}
        )

    def test_newest_enrollment_comes_first(self):
        self.login_as(self.admin)
        response = self.client.get(LIST_URL)
        ids = [e["id"] for e in response.data]
        self.assertEqual(ids, sorted(ids, reverse=True))

    def test_post_is_not_allowed(self):
        self.login_as(self.student)
        response = self.client.post(LIST_URL, {}, format="json")
        self.assertEqual(response.status_code, 405)