from core.models import Option, Question

from .test_quizzes import QuizTestCase

CHANGE_DENIED = "You do not have permission to change this quiz."
TOO_FEW = "A question needs at least 2 options."
ONE_CORRECT = "Exactly one option must be correct."
OPTIONS_LOCKED = "Options cannot be changed here. Use the admin."


def create_url(quiz_id):
    return f"/api/quizzes/{quiz_id}/questions/"


def question_url(pk):
    return f"/api/questions/{pk}/"


class QuestionCreateTests(QuizTestCase):
    def payload(self, **overrides):
        data = {
            "text": "New question",
            "order": 3,
            "options": [
                {"text": "A", "is_correct": True},
                {"text": "B", "is_correct": False},
            ],
        }
        data.update(overrides)
        return data

    def test_owner_can_create(self):
        self.login_as(self.owner)
        response = self.client.post(create_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["quiz"], self.quiz.id)
        self.assertEqual(len(response.data["options"]), 2)
        self.assertEqual(Question.objects.filter(quiz=self.quiz).count(), 3)

    def test_admin_can_create(self):
        self.login_as(self.admin)
        response = self.client.post(create_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_owner_can_create_in_unpublished_quiz_with_default_order(self):
        payload = self.payload()
        del payload["order"]
        self.login_as(self.owner)
        response = self.client.post(create_url(self.hidden_quiz.id), payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["order"], 1)

    def test_quiz_field_in_body_is_ignored(self):
        self.login_as(self.owner)
        response = self.client.post(
            create_url(self.quiz.id), self.payload(quiz=self.hidden_quiz.id), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["quiz"], self.quiz.id)

    def test_option_without_is_correct_defaults_to_false(self):
        self.login_as(self.owner)
        options = [{"text": "A", "is_correct": True}, {"text": "B"}]
        response = self.client.post(
            create_url(self.quiz.id), self.payload(options=options), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data["options"][1]["is_correct"])

    def test_one_option_is_rejected(self):
        self.login_as(self.owner)
        options = [{"text": "Only", "is_correct": True}]
        response = self.client.post(
            create_url(self.quiz.id), self.payload(options=options), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["options"][0]), TOO_FEW)

    def test_no_options_is_rejected(self):
        self.login_as(self.owner)
        payload = self.payload()
        del payload["options"]
        response = self.client.post(create_url(self.quiz.id), payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["options"][0]), TOO_FEW)

    def test_zero_correct_options_is_rejected(self):
        self.login_as(self.owner)
        options = [{"text": "A", "is_correct": False}, {"text": "B", "is_correct": False}]
        response = self.client.post(
            create_url(self.quiz.id), self.payload(options=options), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["options"][0]), ONE_CORRECT)

    def test_two_correct_options_is_rejected(self):
        self.login_as(self.owner)
        options = [{"text": "A", "is_correct": True}, {"text": "B", "is_correct": True}]
        response = self.client.post(
            create_url(self.quiz.id), self.payload(options=options), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["options"][0]), ONE_CORRECT)

    def test_rejected_question_creates_nothing(self):
        self.login_as(self.owner)
        questions_before = Question.objects.count()
        options_before = Option.objects.count()
        options = [{"text": "A", "is_correct": False}, {"text": "B", "is_correct": False}]
        self.client.post(create_url(self.quiz.id), self.payload(options=options), format="json")
        self.assertEqual(Question.objects.count(), questions_before)
        self.assertEqual(Option.objects.count(), options_before)

    def test_duplicate_order_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.post(create_url(self.quiz.id), self.payload(order=1), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["order"][0]),
            "Another question in this quiz already uses order 1.",
        )

    def test_omitted_order_clashes_when_order_1_is_taken(self):
        self.login_as(self.owner)
        payload = self.payload()
        del payload["order"]
        response = self.client.post(create_url(self.quiz.id), payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("order", response.data)

    def test_missing_text_is_rejected(self):
        self.login_as(self.owner)
        payload = self.payload()
        del payload["text"]
        response = self.client.post(create_url(self.quiz.id), payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("text", response.data)

    def test_other_instructor_gets_403_on_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.post(create_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], CHANGE_DENIED)

    def test_other_instructor_gets_404_on_unpublished_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.post(create_url(self.hidden_quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_gets_403_on_published_quiz(self):
        self.login_as(self.student)
        response = self.client.post(create_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.post(create_url(self.hidden_quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_create_requires_token(self):
        response = self.client.post(create_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 401)


class QuestionUpdateTests(QuizTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hidden_q, cls.hidden_q_options = cls.make_question(cls.hidden_quiz, "Hidden Q", order=1)

    def test_owner_can_patch_text(self):
        self.login_as(self.owner)
        response = self.client.patch(question_url(self.q1.id), {"text": "Reworded"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.q1.refresh_from_db()
        self.assertEqual(self.q1.text, "Reworded")

    def test_patch_to_a_free_order_works(self):
        self.login_as(self.owner)
        response = self.client.patch(question_url(self.q1.id), {"order": 5}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["order"], 5)

    def test_patch_to_another_questions_order_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.patch(question_url(self.q1.id), {"order": 2}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["order"][0]),
            "Another question in this quiz already uses order 2.",
        )

    def test_patch_keeping_own_order_is_fine(self):
        self.login_as(self.owner)
        response = self.client.patch(
            question_url(self.q1.id), {"order": 1, "text": "Same order"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_options_in_patch_body_are_rejected(self):
        self.login_as(self.owner)
        options = [{"text": "X", "is_correct": True}, {"text": "Y", "is_correct": False}]
        response = self.client.patch(question_url(self.q1.id), {"options": options}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["options"][0]), OPTIONS_LOCKED)
        self.assertEqual(Option.objects.filter(question=self.q1).count(), 3)

    def test_put_with_text_only_keeps_options(self):
        self.login_as(self.owner)
        response = self.client.put(question_url(self.q1.id), {"text": "Replaced"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["text"], "Replaced")
        self.assertEqual(Option.objects.filter(question=self.q1).count(), 3)

    def test_put_without_text_is_rejected(self):
        self.login_as(self.owner)
        response = self.client.put(question_url(self.q1.id), {"order": 4}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("text", response.data)

    def test_admin_can_patch(self):
        self.login_as(self.admin)
        response = self.client.patch(question_url(self.q1.id), {"text": "By admin"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_other_instructor_gets_403_on_published_quiz_question(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(question_url(self.q1.id), {"text": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], CHANGE_DENIED)
        self.q1.refresh_from_db()
        self.assertEqual(self.q1.text, "Q1")

    def test_other_instructor_gets_404_on_unpublished_quiz_question(self):
        self.login_as(self.other_instructor)
        response = self.client.patch(question_url(self.hidden_q.id), {"text": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_gets_403_on_published_quiz_question(self):
        self.login_as(self.student)
        response = self.client.patch(question_url(self.q1.id), {"text": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_student_gets_404_on_unpublished_quiz_question(self):
        self.login_as(self.student)
        response = self.client.patch(question_url(self.hidden_q.id), {"text": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_quiz_field_cannot_be_changed(self):
        self.login_as(self.owner)
        response = self.client.patch(
            question_url(self.q1.id), {"quiz": self.hidden_quiz.id}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.q1.refresh_from_db()
        self.assertEqual(self.q1.quiz_id, self.quiz.id)

    def test_missing_question_is_404(self):
        self.login_as(self.admin)
        response = self.client.patch(question_url(99999), {"text": "x"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_update_requires_token(self):
        response = self.client.patch(question_url(self.q1.id), {"text": "x"}, format="json")
        self.assertEqual(response.status_code, 401)


class QuestionDeleteTests(QuizTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hidden_q, cls.hidden_q_options = cls.make_question(cls.hidden_quiz, "Hidden Q", order=1)

    def test_owner_can_delete_and_options_go_with_it(self):
        self.login_as(self.owner)
        response = self.client.delete(question_url(self.q1.id))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Question.objects.filter(pk=self.q1.id).exists())
        self.assertFalse(Option.objects.filter(question_id=self.q1.id).exists())
        self.assertTrue(Question.objects.filter(pk=self.q2.id).exists())
        self.assertEqual(Option.objects.filter(question=self.q2).count(), 3)

    def test_admin_can_delete(self):
        self.login_as(self.admin)
        response = self.client.delete(question_url(self.q1.id))
        self.assertEqual(response.status_code, 204)

    def test_other_instructor_cannot_delete_from_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(question_url(self.q1.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Question.objects.filter(pk=self.q1.id).exists())

    def test_student_cannot_delete_from_published_quiz(self):
        self.login_as(self.student)
        response = self.client.delete(question_url(self.q1.id))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Question.objects.filter(pk=self.q1.id).exists())

    def test_other_instructor_gets_404_on_unpublished_quiz_question(self):
        self.login_as(self.other_instructor)
        response = self.client.delete(question_url(self.hidden_q.id))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Question.objects.filter(pk=self.hidden_q.id).exists())

    def test_student_gets_404_on_unpublished_quiz_question(self):
        self.login_as(self.student)
        response = self.client.delete(question_url(self.hidden_q.id))
        self.assertEqual(response.status_code, 404)

    def test_delete_missing_question_is_404(self):
        self.login_as(self.admin)
        response = self.client.delete(question_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_delete_requires_token(self):
        response = self.client.delete(question_url(self.q1.id))
        self.assertEqual(response.status_code, 401)