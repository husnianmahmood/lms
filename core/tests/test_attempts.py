from core.models import Answer, Attempt, Enrollment

from .test_quizzes import QuizTestCase

ONLY_STUDENTS_TAKE = "Only students can take quizzes."
SUBMIT_GATE = "Enroll in this course to take its quizzes."
ALREADY_TAKEN = "You have already taken this quiz."
ONLY_STUDENTS_RESULTS = "Only students have quiz results."
NOT_TAKEN = "You have not taken this quiz yet."
ATTEMPTS_DENIED = "You do not have permission to view attempts."


def submit_url(quiz_id):
    return f"/api/quizzes/{quiz_id}/submit/"


def result_url(quiz_id):
    return f"/api/quizzes/{quiz_id}/result/"


def attempts_url(quiz_id):
    return f"/api/quizzes/{quiz_id}/attempts/"


class AttemptTestCase(QuizTestCase):
    # In the shared quiz, option 0 is correct for Q1 and option 1 is correct for Q2.

    def payload(self, q1_choice=0, q2_choice=1):
        return {
            "answers": [
                {"question": self.q1.id, "option": self.q1_options[q1_choice].id},
                {"question": self.q2.id, "option": self.q2_options[q2_choice].id},
            ]
        }

    def make_attempt(self, student, q1_choice=0, q2_choice=1):
        q1_option = self.q1_options[q1_choice]
        q2_option = self.q2_options[q2_choice]
        score = int(q1_option.is_correct) + int(q2_option.is_correct)
        attempt = Attempt.objects.create(student=student, quiz=self.quiz, score=score, total=2)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option=q1_option)
        Answer.objects.create(attempt=attempt, question=self.q2, selected_option=q2_option)
        return attempt


class SubmitTests(AttemptTestCase):
    def test_perfect_score(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 2)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(Attempt.objects.filter(student=self.student, quiz=self.quiz).count(), 1)
        self.assertEqual(Answer.objects.count(), 2)

    def test_partial_score(self):
        self.login_as(self.student)
        response = self.client.post(
            submit_url(self.quiz.id), self.payload(q1_choice=0, q2_choice=0), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 1)
        self.assertEqual(response.data["total"], 2)

    def test_all_wrong_scores_zero(self):
        self.login_as(self.student)
        response = self.client.post(
            submit_url(self.quiz.id), self.payload(q1_choice=1, q2_choice=0), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 0)

    def test_score_in_body_is_ignored(self):
        body = self.payload(q1_choice=1, q2_choice=0)
        body["score"] = 99
        body["total"] = 99
        self.login_as(self.student)
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 0)
        self.assertEqual(response.data["total"], 2)

    def test_response_has_a_review_with_the_correct_answers(self):
        self.login_as(self.student)
        response = self.client.post(
            submit_url(self.quiz.id), self.payload(q1_choice=1, q2_choice=1), format="json"
        )
        self.assertEqual(
            set(response.data.keys()),
            {"id", "quiz", "score", "total", "submitted_at", "questions"},
        )
        review = response.data["questions"]
        self.assertEqual([q["text"] for q in review], ["Q1", "Q2"])
        first = review[0]
        self.assertEqual(
            set(first.keys()),
            {"question", "text", "order", "options", "selected_option", "correct_option", "is_correct"},
        )
        self.assertEqual(first["correct_option"], self.q1_options[0].id)
        self.assertEqual(first["selected_option"], self.q1_options[1].id)
        self.assertFalse(first["is_correct"])
        self.assertTrue(review[1]["is_correct"])
        for option in first["options"]:
            self.assertEqual(set(option.keys()), {"id", "text"})

    def test_submit_requires_token(self):
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_not_enrolled_student_is_blocked(self):
        self.login_as(self.other_student)
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], SUBMIT_GATE)
        self.assertEqual(Attempt.objects.count(), 0)

    def test_second_attempt_is_rejected(self):
        self.login_as(self.student)
        first = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        second = self.client.post(
            submit_url(self.quiz.id), self.payload(q1_choice=1, q2_choice=0), format="json"
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.data["detail"], ALREADY_TAKEN)
        self.assertEqual(Attempt.objects.count(), 1)
        self.assertEqual(Attempt.objects.get().score, 2)

    def test_two_students_can_each_take_the_quiz(self):
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.login_as(self.student)
        self.assertEqual(self.client.post(submit_url(self.quiz.id), self.payload(), format="json").status_code, 201)
        self.login_as(self.other_student)
        self.assertEqual(self.client.post(submit_url(self.quiz.id), self.payload(), format="json").status_code, 201)
        self.assertEqual(Attempt.objects.count(), 2)

    def test_admin_cannot_take_quiz(self):
        self.login_as(self.admin)
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS_TAKE)

    def test_owner_cannot_take_quiz(self):
        self.login_as(self.owner)
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS_TAKE)

    def test_other_instructor_cannot_take_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.post(submit_url(self.quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS_TAKE)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(self.hidden_quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_student_gets_404_on_quiz_in_draft_course(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(self.draft_course_quiz.id), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_missing_quiz_is_404(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(99999), self.payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_missing_answers_field_is_rejected(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(self.quiz.id), {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("answers", response.data)

    def test_empty_answers_list_is_rejected(self):
        self.login_as(self.student)
        response = self.client.post(submit_url(self.quiz.id), {"answers": []}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["answers"][0]),
            f"Please answer every question. Missing: {sorted([self.q1.id, self.q2.id])}.",
        )

    def test_unanswered_question_is_rejected(self):
        self.login_as(self.student)
        body = {"answers": [{"question": self.q1.id, "option": self.q1_options[0].id}]}
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["answers"][0]),
            f"Please answer every question. Missing: [{self.q2.id}].",
        )

    def test_question_answered_twice_is_rejected(self):
        self.login_as(self.student)
        option = self.q1_options[0].id
        body = {
            "answers": [
                {"question": self.q1.id, "option": option},
                {"question": self.q1.id, "option": option},
                {"question": self.q2.id, "option": self.q2_options[1].id},
            ]
        }
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["answers"][0]),
            f"Question {self.q1.id} was answered more than once.",
        )

    def test_question_from_another_quiz_is_rejected(self):
        other_question, other_options = self.make_question(self.hidden_quiz, "Other", order=1)
        self.login_as(self.student)
        body = self.payload()
        body["answers"].append({"question": other_question.id, "option": other_options[0].id})
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["answers"][0]),
            f"Question {other_question.id} is not part of this quiz.",
        )

    def test_option_of_another_question_is_rejected(self):
        self.login_as(self.student)
        wrong_option = self.q2_options[0].id
        body = {
            "answers": [
                {"question": self.q1.id, "option": wrong_option},
                {"question": self.q2.id, "option": self.q2_options[1].id},
            ]
        }
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            str(response.data["answers"][0]),
            f"Option {wrong_option} does not belong to question {self.q1.id}.",
        )

    def test_non_integer_ids_are_rejected(self):
        self.login_as(self.student)
        body = {"answers": [{"question": "abc", "option": "xyz"}]}
        response = self.client.post(submit_url(self.quiz.id), body, format="json")
        self.assertEqual(response.status_code, 400)

    def test_failed_submit_creates_no_attempt(self):
        self.login_as(self.student)
        self.client.post(submit_url(self.quiz.id), {"answers": []}, format="json")
        self.assertEqual(Attempt.objects.count(), 0)
        self.assertEqual(Answer.objects.count(), 0)

    def test_quiz_without_questions_cannot_be_taken(self):
        empty = self.make_quiz(self.course, "Empty", True)
        self.login_as(self.student)
        response = self.client.post(submit_url(empty.id), {"answers": []}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["answers"][0]), "This quiz has no questions.")

    def test_get_is_not_allowed(self):
        self.login_as(self.student)
        response = self.client.get(submit_url(self.quiz.id))
        self.assertEqual(response.status_code, 405)


class ResultTests(AttemptTestCase):
    def test_result_requires_token(self):
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 401)

    def test_student_sees_own_result(self):
        self.make_attempt(self.student)
        self.login_as(self.student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 2)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(response.data["quiz"], self.quiz.id)

    def test_result_before_attempt_is_404(self):
        self.login_as(self.student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["detail"], NOT_TAKEN)

    def test_student_cannot_see_another_students_result(self):
        self.make_attempt(self.student)
        self.login_as(self.other_student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["detail"], NOT_TAKEN)

    def test_admin_gets_403(self):
        self.login_as(self.admin)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS_RESULTS)

    def test_owner_gets_403(self):
        self.login_as(self.owner)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ONLY_STUDENTS_RESULTS)

    def test_other_instructor_gets_403(self):
        self.login_as(self.other_instructor)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.get(result_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_missing_quiz_is_404(self):
        self.login_as(self.student)
        response = self.client.get(result_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_result_is_still_visible_after_unenrolling(self):
        self.make_attempt(self.student)
        Enrollment.objects.filter(student=self.student, course=self.course).delete()
        self.login_as(self.student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)

    def test_review_flags_right_and_wrong_answers(self):
        self.make_attempt(self.student, q1_choice=0, q2_choice=0)
        self.login_as(self.student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.data["score"], 1)
        review = response.data["questions"]
        self.assertTrue(review[0]["is_correct"])
        self.assertFalse(review[1]["is_correct"])
        self.assertEqual(review[1]["selected_option"], self.q2_options[0].id)
        self.assertEqual(review[1]["correct_option"], self.q2_options[1].id)

    def test_score_stays_when_a_question_is_deleted_later(self):
        from core.models import Question

        self.make_attempt(self.student)
        Question.objects.filter(pk=self.q2.id).delete()
        self.login_as(self.student)
        response = self.client.get(result_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 2)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(len(response.data["questions"]), 1)


class AttemptsListTests(AttemptTestCase):
    def test_attempts_require_token(self):
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(response.status_code, 401)

    def test_owner_sees_scores_only(self):
        self.make_attempt(self.student)
        self.login_as(self.owner)
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        row = response.data[0]
        self.assertEqual(
            set(row.keys()),
            {"id", "student", "student_username", "score", "total", "submitted_at"},
        )
        self.assertEqual(row["student_username"], "t_student")
        self.assertEqual(row["score"], 2)

    def test_admin_sees_attempts(self):
        self.make_attempt(self.student)
        self.login_as(self.admin)
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_other_instructor_gets_403_on_published_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ATTEMPTS_DENIED)

    def test_student_gets_403_on_published_quiz(self):
        self.make_attempt(self.student)
        self.login_as(self.student)
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], ATTEMPTS_DENIED)

    def test_student_gets_404_on_unpublished_quiz(self):
        self.login_as(self.student)
        response = self.client.get(attempts_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_other_instructor_gets_404_on_unpublished_quiz(self):
        self.login_as(self.other_instructor)
        response = self.client.get(attempts_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 404)

    def test_owner_gets_empty_list_for_quiz_without_attempts(self):
        self.login_as(self.owner)
        response = self.client.get(attempts_url(self.hidden_quiz.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_only_attempts_of_this_quiz_are_listed(self):
        Attempt.objects.create(student=self.student, quiz=self.hidden_quiz, score=0, total=1)
        self.make_attempt(self.other_student)
        self.login_as(self.owner)
        response = self.client.get(attempts_url(self.quiz.id))
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["student"], self.other_student.id)

    def test_missing_quiz_is_404(self):
        self.login_as(self.admin)
        response = self.client.get(attempts_url(99999))
        self.assertEqual(response.status_code, 404)

    def test_post_is_not_allowed(self):
        self.login_as(self.owner)
        response = self.client.post(attempts_url(self.quiz.id), {}, format="json")
        self.assertEqual(response.status_code, 405)