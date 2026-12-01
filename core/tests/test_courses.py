from core.models import Course, Lesson

from .base import BaseAPITestCase

LIST_URL = "/api/courses/"


def detail_url(pk):
    return f"/api/courses/{pk}/"


class CourseTestCase(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.pub = cls.make_course(cls.owner, "Published", True)
        cls.draft_own = cls.make_course(cls.owner, "Owner draft", False)
        cls.draft_other = cls.make_course(cls.other_instructor, "Other draft", False)


class CourseListTests(CourseTestCase):
    def ids(self, response):
        return {c["id"] for c in response.data}

    def test_list_requires_token(self):
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 401)

    def test_student_sees_only_published(self):
        self.login_as(self.student)
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.ids(response), {self.pub.id})

    def test_owner_sees_published_and_own_drafts(self):
        self.login_as(self.owner)
        response = self.client.get(LIST_URL)
        self.assertEqual(self.ids(response), {self.pub.id, self.draft_own.id})

    def test_other_instructor_sees_published_and_own_drafts(self):
        self.login_as(self.other_instructor)
        response = self.client.get(LIST_URL)
        self.assertEqual(self.ids(response), {self.pub.id, self.draft_other.id})

    def test_admin_sees_everything(self):
        self.login_as(self.admin)
        response = self.client.get(LIST_URL)
        self.assertEqual(
            self.ids(response),
            {self.pub.id, self.draft_own.id, self.draft_other.id},
        )


class CourseCreateTests(CourseTestCase):
    def payload(self, **overrides):
        data = {"title": "New course", "description": "About it"}
        data.update(overrides)
        return data

    def test_owner_instructor_can_create(self):
        self.login_as(self.owner)
        response = self.client.post(LIST_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["instructor"], self.owner.id)
        self.assertEqual(response.data["instructor_username"], "t_owner")

    def test_admin_can_create_and_becomes_instructor(self):
        self.login_as(self.admin)
        response = self.client.post(LIST_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["instructor"], self.admin.id)

    def test_instructor_field_in_body_is_ignored(self):
        self.login_as(self.owner)
        response = self.client.post(
            LIST_URL,
            self.payload(instructor=self.other_instructor.id),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["instructor"], self.owner.id)

    def test_new_course_is_unpublished_by_default(self):
        self.login_as(self.owner)
        response = self.client.post(LIST_URL, self.payload(), format="json")
        self.assertFalse(response.data["is_published"])

    def test_student_cannot_create(self):
        self.login_as(self.student)
        response = self.client.post(LIST_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_create_requires_token(self):
        response = self.client.post(LIST_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_create_without_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(LIST_URL, {"description": "x"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)


class CourseDetailTests(CourseTestCase):
    def test_student_can_read_published(self):
        self.login_as(self.student)
        response = self.client.get(detail_url(self.pub.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Published")

    def test_student_gets_404_on_draft(self):
        self.login_as(self.student)
        response = self.client.get(detail_url(self.draft_own.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_someone_elses_draft(self):
        self.login_as(self.other_instructor)
        response = self.client.get(detail_url(self.draft_own.id))
        self.assertEqual(response.status_code, 404)

    def test_instructor_can_read_own_draft(self):
        self.login_as(self.other_instructor)
        response = self.client.get(detail_url(self.draft_other.id))
        self.assertEqual(response.status_code, 200)

    def test_owner_can_read_own_draft(self):
        self.login_as(self.owner)
        response = self.client.get(detail_url(self.draft_own.id))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_read_any_draft(self):
        self.login_as(self.admin)
        response = self.client.get(detail_url(self.draft_other.id))
        self.assertEqual(response.status_code, 200)

    def test_missing_course_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(detail_url(99999))
        self.assertEqual(response.status_code, 404)


class CourseUpdateTests(CourseTestCase):
    def test_owner_can_patch(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.pub.id), {"title": "Renamed"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.pub.refresh_from_db()
        self.assertEqual(self.pub.title, "Renamed")

    def test_admin_can_patch_any_course(self):
        self.login_as(self.admin)
        response = self.client.patch(
            detail_url(self.pub.id), {"title": "By admin"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_other_instructor_gets_403_on_published_course(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(
            detail_url(self.pub.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.pub.refresh_from_db()
        self.assertEqual(self.pub.title, "Published")

    def test_other_instructor_gets_404_on_hidden_draft(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(
            detail_url(self.draft_own.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_student_cannot_patch_published_course(self):
        self.login_as(self.student)
        response = self.client.patch(
            detail_url(self.pub.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_instructor_field_cannot_be_changed(self):
        self.login_as(self.owner)
        response = self.client.patch(
            detail_url(self.pub.id),
            {"instructor": self.other_instructor.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.pub.refresh_from_db()
        self.assertEqual(self.pub.instructor_id, self.owner.id)

    def test_put_without_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.put(
            detail_url(self.pub.id), {"description": "only this"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)

    def test_put_with_full_body_works(self):
        self.login_as(self.owner)
        response = self.client.put(
            detail_url(self.pub.id),
            {"title": "Replaced", "description": "New text", "is_published": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Replaced")

    def test_publishing_makes_course_visible_to_students(self):
        self.login_as(self.owner)
        self.client.patch(
            detail_url(self.draft_own.id), {"is_published": True}, format="json"
        )
        self.login_as(self.student)
        response = self.client.get(detail_url(self.draft_own.id))
        self.assertEqual(response.status_code, 200)


class CourseDeleteTests(CourseTestCase):
    def test_owner_can_delete(self):
        self.login_as(self.owner)
        response = self.client.delete(detail_url(self.pub.id))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Course.objects.filter(pk=self.pub.id).exists())

    def test_admin_can_delete_any_course(self):
        self.login_as(self.admin)
        response = self.client.delete(detail_url(self.draft_other.id))
        self.assertEqual(response.status_code, 204)

    def test_other_instructor_cannot_delete(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(detail_url(self.pub.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Course.objects.filter(pk=self.pub.id).exists())

    def test_student_cannot_delete(self):
        self.login_as(self.student)
        response = self.client.delete(detail_url(self.pub.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Course.objects.filter(pk=self.pub.id).exists())

    def test_deleting_a_course_deletes_its_lessons(self):
        Lesson.objects.create(course=self.pub, title="L1", content="c", order=1)
        self.login_as(self.owner)
        self.client.delete(detail_url(self.pub.id))
        self.assertEqual(Lesson.objects.count(), 0)