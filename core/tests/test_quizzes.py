from core.models import Enrollment, Option, Question, Quiz

from .base import BaseAPITestCase

LIST_GATE = "Enroll in this course to read its quizzes."
CREATE_DENIED = "You do not have permission to create quizzes in this course."
CHANGE_DENIED = "You do not have permission to change this quiz."


def list_url(course_id):
    return f"/api/courses/{course_id}/quizzes/"


def quiz_url(pk):
    return f"/api/quizzes/{pk}/"


class QuizTestCase(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.course = cls.make_course(cls.owner, "Pub", True)
        cls.draft_course = cls.make_course(cls.owner, "Draft", False)
        Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.quiz = cls.make_quiz(cls.course, "Live quiz", True)
        cls.hidden_quiz = cls.make_quiz(cls.course, "Hidden quiz", False)
        cls.draft_course_quiz = cls.make_quiz(cls.draft_course, "In draft course", True)
        # question 2 is created first on purpose, to prove sorting by order
        cls.q2, cls.q2_options = cls.make_question(cls.quiz, "Q2", order=2, correct=1)
        cls.q1, cls.q1_options = cls.make_question(cls.quiz, "Q1", order=1, correct=0)


class QuizListTests(QuizTestCase):
    def titles(self, response):
        return {q["title"] for q in response.data}

    def test_list_requires_token(self):
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 401)

    def test_enrolled_student_sees_only_published_quizzes(self):
        self.login_as(self.student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.titles(response), {"Live quiz"})

    def test_not_enrolled_student_is_blocked(self):
        self.login_as(self.other_student)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], LIST_GATE)

    def test_owner_sees_published_and_unpublished(self):
        self.login_as(self.owner)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(self.titles(response), {"Live quiz", "Hidden quiz"})

    def test_admin_sees_published_and_unpublished(self):
        self.login_as(self.admin)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(self.titles(response), {"Live quiz", "Hidden quiz"})

    def test_other_instructor_sees_only_published_quizzes(self):
        self.login_as(self.other_instructor)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.titles(response), {"Live quiz"})

    def test_student_gets_404_on_draft_course(self):
        self.login_as(self.student)
        response = self.client.get(list_url(self.draft_course.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_someone_elses_draft_course(self):
        self.login_as(self.other_instructor)
        response = self.client.get(list_url(self.draft_course.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_can_list_quizzes_of_own_draft_course(self):
        self.login_as(self.owner)
        response = self.client.get(list_url(self.draft_course.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.titles(response), {"In draft course"})

    def test_missing_course_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(list_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_list_item_shape(self):
        self.login_as(self.owner)
        response = self.client.get(list_url(self.course.id))
        self.assertEqual(
            set(response.data[0].keys()),
            {"id", "course", "title", "description", "is_published", "created_at"},
        )


class QuizCreateTests(QuizTestCase):
    def payload(self, **overrides):
        data = {"title": "New quiz", "description": "About it"}
        data.update(overrides)
        return data

    def test_owner_can_create_and_quiz_starts_unpublished(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["course"], self.course.id)
        self.assertFalse(response.data["is_published"])

    def test_admin_can_create(self):
        self.login_as(self.admin)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_owner_can_create_in_own_draft_course(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.draft_course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_course_field_in_body_is_ignored(self):
        self.login_as(self.owner)
        response = self.client.post(
            list_url(self.course.id), self.payload(course=self.draft_course.id), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["course"], self.course.id)

    def test_quiz_can_be_published_at_creation(self):
        self.login_as(self.owner)
        response = self.client.post(
            list_url(self.course.id), self.payload(is_published=True), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_published"])

    def test_description_is_optional(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), {"title": "Bare"}, format="json")
        self.assertEqual(response.status_code, 201)

    def test_other_instructor_gets_403_on_published_course(self):
        self.login_as(self.other_instructor)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], CREATE_DENIED)

    def test_other_instructor_gets_404_on_hidden_draft_course(self):
        self.login_as(self.other_instructor)
        response = self.client.post(list_url(self.draft_course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_cannot_create(self):
        self.login_as(self.other_student)
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], CREATE_DENIED)

    def test_create_requires_token(self):
        response = self.client.post(list_url(self.course.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_missing_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(list_url(self.course.id), {"description": "x"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)


class QuizDetailTests(QuizTestCase):
    def test_detail_requires_token(self):
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 401)

    def test_enrolled_student_sees_questions_without_answers(self):
        self.login_as(self.student)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        questions = response.data["questions"]
        self.assertEqual([q["text"] for q in questions], ["Q1", "Q2"])
        for q in questions:
            self.assertEqual(set(q.keys()), {"id", "text", "order", "options"})
            for o in q["options"]:
                self.assertEqual(set(o.keys()), {"id", "text"})

    def test_not_enrolled_student_is_blocked(self):
        self.login_as(self.other_student)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], LIST_GATE)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.get(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_student_gets_404_on_quiz_in_draft_course(self):
        self.login_as(self.student)
        response = self.client.get(quiz_url(self.draft_course_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_sees_which_option_is_correct(self):
        self.login_as(self.owner)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        questions = response.data["questions"]
        for q in questions:
            self.assertEqual(sum(1 for o in q["options"] if o["is_correct"]), 1)
        first_correct = [o["id"] for o in questions[0]["options"] if o["is_correct"]]
        self.assertEqual(first_correct, [self.q1_options[0].id])

    def test_owner_can_read_unpublished_quiz(self):
        self.login_as(self.owner)
        response = self.client.get(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["questions"], [])

    def test_admin_sees_which_option_is_correct(self):
        self.login_as(self.admin)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertIn("is_correct", response.data["questions"][0]["options"][0])

    def test_other_instructor_gets_the_student_view_of_a_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("is_correct", response.data["questions"][0]["options"][0])

    def test_other_instructor_gets_404_on_unpublished_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.get(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_quiz_in_someone_elses_draft_course(self):
        self.login_as(self.other_instructor)
        response = self.client.get(quiz_url(self.draft_course_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_can_read_quiz_in_own_draft_course(self):
        self.login_as(self.owner)
        response = self.client.get(quiz_url(self.draft_course_quiz.id))
        self.assertEqual(response.status_code, 200)

    def test_missing_quiz_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(quiz_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_detail_top_level_keys(self):
        self.login_as(self.owner)
        response = self.client.get(quiz_url(self.quiz.id))
        self.assertEqual(
            set(response.data.keys()),
            {"id", "course", "title", "description", "is_published", "created_at", "questions"},
        )


class QuizUpdateTests(QuizTestCase):
    def test_owner_can_patch(self):
        self.login_as(self.owner)
        response = self.client.patch(quiz_url(self.quiz.id), {"title": "Renamed"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, "Renamed")

    def test_publishing_makes_the_quiz_visible_to_students(self):
        self.login_as(self.owner)
        self.client.patch(quiz_url(self.hidden_quiz.id), {"is_published": True}, format="json")
        self.login_as(self.student)
        response = self.client.get(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_patch(self):
        self.login_as(self.admin)
        response = self.client.patch(quiz_url(self.quiz.id), {"title": "By admin"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_other_instructor_gets_403_on_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(quiz_url(self.quiz.id), {"title": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], CHANGE_DENIED)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, "Live quiz")

    def test_other_instructor_gets_404_on_unpublished_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(quiz_url(self.hidden_quiz.id), {"title": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_gets_403_on_published_quiz(self):
        self.login_as(self.student)
        response = self.client.patch(quiz_url(self.quiz.id), {"title": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.patch(quiz_url(self.hidden_quiz.id), {"title": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_course_field_cannot_be_changed(self):
        self.login_as(self.owner)
        response = self.client.patch(
            quiz_url(self.quiz.id), {"course": self.draft_course.id}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.course_id, self.course.id)

    def test_put_without_title_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.put(quiz_url(self.quiz.id), {"description": "only"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)

    def test_put_with_full_body_works(self):
        self.login_as(self.owner)
        response = self.client.put(
            quiz_url(self.quiz.id),
            {"title": "Replaced", "description": "New", "is_published": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Replaced")

    def test_update_requires_token(self):
        response = self.client.patch(quiz_url(self.quiz.id), {"title": "x"}, format="json")
        self.assertEqual(response.status_code, 401)


class QuizDeleteTests(QuizTestCase):
    def test_owner_can_delete(self):
        self.login_as(self.owner)
        response = self.client.delete(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Quiz.objects.filter(pk=self.quiz.id).exists())

    def test_admin_can_delete(self):
        self.login_as(self.admin)
        response = self.client.delete(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 204)

    def test_other_instructor_cannot_delete_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Quiz.objects.filter(pk=self.quiz.id).exists())

    def test_student_cannot_delete_published_quiz(self):
        self.login_as(self.student)
        response = self.client.delete(quiz_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Quiz.objects.filter(pk=self.quiz.id).exists())

    def test_other_instructor_gets_404_on_unpublished_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Quiz.objects.filter(pk=self.hidden_quiz.id).exists())

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.delete(quiz_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_deleting_a_quiz_deletes_its_questions_and_options(self):
        self.login_as(self.owner)
        self.client.delete(quiz_url(self.quiz.id))
        self.assertEqual(Question.objects.count(), 0)
        self.assertEqual(Option.objects.count(), 0)