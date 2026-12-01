from core.models import Course, Enrollment, Lesson

from .base import BaseAPITestCase

GATE_MESSAGE = "Enroll in this course to read its lessons."


def list_url(course_id):
    return f"/api/courses/{course_id}/lessons/"


def detail_url(pk):
    return f"/api/lessons/{pk}/"


class LessonTestCase(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.course = cls.make_course(cls.owner, "Published", True)
        cls.draft = cls.make_course(cls.owner, "Draft", False)
        # created in reverse order on purpose, to prove the list is sorted by order
        cls.lesson2 = Lesson.objects.create(course=cls.course, title="Second", content="c", order=2)
        cls.lesson1 = Lesson.objects.create(course=cls.course, title="First", content="c", order=1)
        cls.draft_lesson = Lesson.objects.create(course=cls.draft, title="Draft lesson", content="c", order=1)
        Enrollment.objects.create(student=cls.student, course=cls.course)


class LessonListTests(LessonTestCase):
    def test_list_requires_token(self):
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 401)

    def test_enrolled_student_gets_lessons_sorted_by_order(self):
        self.login_as(self.student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([l["title"] for l in response.data], ["First", "Second"])

    def test_not_enrolled_student_is_blocked(self):
        self.login_as(self.other_student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], GATE_MESSAGE)

    def test_gate_opens_after_enrolling(self):
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.login_as(self.other_student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)

    def test_access_is_lost_after_unenrolling(self):
        Enrollment.objects.filter(student=self.student, course=self.course).delete()
        self.login_as(self.student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 403)

    def test_admin_is_not_gated(self):
        self.login_as(self.admin)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_other_instructor_is_not_gated_on_published_course(self):
        self.login_as(self.other_instructor)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)

    def test_owner_can_list_lessons_of_own_draft(self):
        self.login_as(self.owner)
        response = self.client.get(list_url(self.draft.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_student_gets_404_on_draft_course(self):
        self.login_as(self.student)
        response = self.client.get(list_url(self.draft.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_someone_elses_draft(self):
        self.login_as(self.other_instructor)
        response = self.client.get(list_url(self.draft.id))
        self.assertEqual(response.status_code, 404)

    def test_missing_course_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(list_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_enrolled_student_gets_404_after_course_is_unpublished(self):
        Course.objects.filter(pk=self.course.id).update(is_published=False)
        self.login_as(self.student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 404)


class LessonCreateTests(LessonTestCase):
    def payload(self, **overrides):
        data = {"title": "New lesson", "content": "Body", "order": 5}
        data.update(overrides)
        return data

    def test_owner_can_create(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["course"], self.course.id)
        self.assertEqual(response.data["order"], 5)

    def test_admin_can_create(self):
        self.login_as(self.admin)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_owner_can_create_in_own_draft_course(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.draft.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_course_field_in_body_is_ignored(self):
        self.login_as(self.owner)
        response = self.client.post(
            list_url(self.course.id), self.payload(course=self.draft.id), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["course"], self.course.id)

    def test_other_instructor_gets_403_on_published_course(self):
        self.login_as(self.other_instructor)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_other_instructor_gets_404_on_hidden_draft(self):
        self.login_as(self.other_instructor)
        response = self.client.post(list_url(self.draft.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_cannot_create(self):
        self.login_as(self.student)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_create_requires_token(self):
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_missing_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), {"order": 7}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)

    def test_duplicate_order_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), self.payload(order=2), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["order"][0]),
            "Another lesson in this course already uses order 2.",
        )

    def test_omitted_order_clashes_when_order_1_is_taken(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), {"title": "No order"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("order", response.data)

    def test_omitted_order_defaults_to_1_in_an_empty_course(self):
        empty = self.make_course(self.owner, "Empty", True)
        self.login_as(self.owner)
        response = self.client.post(list_url(empty.id), {"title": "First"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["order"], 1)

    def test_same_order_is_allowed_in_a_different_course(self):
        other = self.make_course(self.owner, "Other", True)
        self.login_as(self.owner)
        response = self.client.post(list_url(other.id), self.payload(order=1), format="json")
        self.assertEqual(response.status_code, 201)

    def test_content_is_optional(self):
        self.login_as(self.owner)
        response = self.client.post(
            list_url(self.course.id), {"title": "Empty body", "order": 9}, format="json"
        )
        self.assertEqual(response.status_code, 201)

    def test_negative_order_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), self.payload(order=-1), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("order", response.data)


class LessonDetailTests(LessonTestCase):
    def test_enrolled_student_can_read(self):
        self.login_as(self.student)
        response = self.client.get(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "First")

    def test_not_enrolled_student_is_blocked(self):
        self.login_as(self.other_student)
        response = self.client.get(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], GATE_MESSAGE)

    def test_student_gets_404_on_draft_lesson(self):
        self.login_as(self.student)
        response = self.client.get(detail_url(self.draft_lesson.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_draft_lesson(self):
        self.login_as(self.other_instructor)
        response = self.client.get(detail_url(self.draft_lesson.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_can_read_draft_lesson(self):
        self.login_as(self.owner)
        response = self.client.get(detail_url(self.draft_lesson.id))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_read_any_lesson(self):
        self.login_as(self.admin)
        response = self.client.get(detail_url(self.draft_lesson.id))
        self.assertEqual(response.status_code, 200)

    def test_missing_lesson_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(detail_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_detail_requires_token(self):
        response = self.client.get(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 401)


class LessonUpdateTests(LessonTestCase):
    def test_owner_can_patch(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"title": "Renamed"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.lesson1.refresh_from_db()
        self.assertEqual(self.lesson1.title, "Renamed")

    def test_admin_can_patch(self):
        self.login_as(self.admin)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"title": "By admin"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_other_instructor_gets_403_on_published_lesson(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.lesson1.refresh_from_db()
        self.assertEqual(self.lesson1.title, "First")

    def test_other_instructor_gets_404_on_hidden_draft_lesson(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(
            detail_url(self.draft_lesson.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_student_cannot_patch(self):
        self.login_as(self.student)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_course_field_cannot_be_changed(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"course": self.draft.id}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.lesson1.refresh_from_db()
        self.assertEqual(self.lesson1.course_id, self.course.id)

    def test_patch_to_another_lessons_order_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"order": 2}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["order"][0]),
            "Another lesson in this course already uses order 2.",
        )

    def test_patch_keeping_own_order_is_fine(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"order": 1, "title": "Same order"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_patch_to_a_free_order_works(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.lesson1.id), {"order": 5}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["order"], 5)

    def test_put_without_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.put(
            detail_url(self.lesson1.id), {"content": "only this"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)

    def test_put_with_full_body_works(self):
        self.login_as(self.owner)
        response = self.client.put(
            detail_url(self.lesson1.id),
            {"title": "Replaced", "content": "New body", "order": 8},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Replaced")

    def test_put_keeping_own_order_is_fine(self):
        self.login_as(self.owner)
        response = self.client.put(
            detail_url(self.lesson1.id),
            {"title": "Replaced", "content": "x", "order": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 200)


class LessonDeleteTests(LessonTestCase):
    def test_owner_can_delete(self):
        self.login_as(self.owner)
        response = self.client.delete(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Lesson.objects.filter(pk=self.lesson1.id).exists())

    def test_admin_can_delete_and_it_is_gone_afterwards(self):
        self.login_as(self.admin)
        self.assertEqual(self.client.delete(detail_url(self.lesson1.id)).status_code, 204)
        self.assertEqual(self.client.get(detail_url(self.lesson1.id)).status_code, 404)

    def test_other_instructor_cannot_delete(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson1.id).exists())

    def test_student_cannot_delete(self):
        self.login_as(self.student)
        response = self.client.delete(detail_url(self.lesson1.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson1.id).exists())

    def test_other_instructor_gets_404_on_hidden_draft_lesson(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(detail_url(self.draft_lesson.id))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Lesson.objects.filter(pk=self.draft_lesson.id).exists())