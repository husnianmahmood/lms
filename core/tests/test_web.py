from django.urls import reverse

from core.models import Course, Enrollment, Lesson, Option, Question, Quiz

from .base import BaseAPITestCase

PASSWORD = "pass12345"


class WebTestCase(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.course = cls.make_course(cls.owner, "Pub", True)
        cls.draft_course = cls.make_course(cls.other_instructor, "Draft", False)
        Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.quiz = cls.make_quiz(cls.course, "Live quiz", True)
        cls.hidden_quiz = cls.make_quiz(cls.course, "Hidden quiz", False)
        cls.question, cls.options = cls.make_question(cls.quiz, "Q1")

    def web_login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    def manage_urls(self):
        """Pages only a quiz manager may open, for the published quiz."""
        return [
            reverse("web:quiz_create", args=[self.course.id]),
            reverse("web:quiz_edit", args=[self.quiz.id]),
            reverse("web:quiz_delete", args=[self.quiz.id]),
            reverse("web:quiz_attempts", args=[self.quiz.id]),
            reverse("web:question_create", args=[self.quiz.id]),
            reverse("web:question_edit", args=[self.question.id]),
            reverse("web:question_delete", args=[self.question.id]),
        ]


class WebAccessTests(WebTestCase):
    def test_anonymous_is_redirected_to_login(self):
        urls = self.manage_urls() + [
            reverse("web:dashboard"),
            reverse("web:course_list"),
            reverse("web:quiz_take", args=[self.quiz.id]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn("login", response["Location"])

    def test_student_gets_403_on_manage_pages(self):
        self.web_login(self.student)
        for url in self.manage_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_other_instructor_gets_403_on_manage_pages(self):
        self.web_login(self.other_instructor)
        for url in self.manage_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_owner_and_admin_can_open_manage_pages(self):
        for user in (self.owner, self.admin):
            self.client.logout()
            self.web_login(user)
            for url in self.manage_urls():
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_hidden_quiz_is_404_for_student_and_other_instructor(self):
        url = reverse("web:quiz_take", args=[self.hidden_quiz.id])
        for user in (self.student, self.other_instructor):
            self.client.logout()
            self.web_login(user)
            with self.subTest(user=user.username):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_other_instructor_gets_404_in_hidden_draft_course(self):
        self.web_login(self.owner)
        url = reverse("web:quiz_create", args=[self.draft_course.id])
        self.assertEqual(self.client.get(url).status_code, 404)



class WebQuizFormTests(WebTestCase):
    def question_data(self, **changes):
        data = {
            "text": "New question",
            "order": 5,
            "option_1": "A",
            "option_2": "B",
            "option_3": "C",
            "option_4": "",
            "correct": "2",
        }
        data.update(changes)
        return data

    def post_question(self, data):
        url = reverse("web:question_create", args=[self.quiz.id])
        return self.client.post(url, data)

    # ---- quiz create ----
    def test_owner_creates_draft_quiz(self):
        self.web_login(self.owner)
        url = reverse("web:quiz_create", args=[self.course.id])
        response = self.client.post(url, {"title": "Fresh", "description": "d"})
        quiz = Quiz.objects.get(title="Fresh")
        self.assertRedirects(response, reverse("web:quiz_take", args=[quiz.id]))
        self.assertEqual(quiz.course_id, self.course.id)
        self.assertFalse(quiz.is_published)

    def test_quiz_create_requires_title(self):
        self.web_login(self.owner)
        before = Quiz.objects.count()
        url = reverse("web:quiz_create", args=[self.course.id])
        response = self.client.post(url, {"title": "", "description": ""})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Quiz.objects.count(), before)

    def test_student_cannot_post_a_quiz(self):
        self.web_login(self.student)
        before = Quiz.objects.count()
        url = reverse("web:quiz_create", args=[self.course.id])
        response = self.client.post(url, {"title": "Sneaky", "description": ""})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Quiz.objects.count(), before)

    # ---- question create ----
    def test_valid_question_is_saved_with_one_correct_option(self):
        self.web_login(self.owner)
        response = self.post_question(self.question_data())
        self.assertRedirects(response, reverse("web:quiz_take", args=[self.quiz.id]))
        question = Question.objects.get(quiz=self.quiz, order=5)
        options = list(question.options.all())
        self.assertEqual(len(options), 3)
        self.assertEqual([o.text for o in options if o.is_correct], ["B"])

    def test_question_with_one_option_is_rejected(self):
        self.web_login(self.owner)
        before = Question.objects.count()
        data = self.question_data(option_2="", option_3="", correct="1")
        response = self.post_question(data)
        self.assertContains(response, "at least 2 options")
        self.assertEqual(Question.objects.count(), before)

    def test_question_without_correct_choice_is_rejected(self):
        self.web_login(self.owner)
        before = Question.objects.count()
        response = self.post_question(self.question_data(correct=""))
        self.assertContains(response, "Choose which option is correct")
        self.assertEqual(Question.objects.count(), before)

    def test_correct_choice_must_be_a_filled_option(self):
        self.web_login(self.owner)
        before = Question.objects.count()
        response = self.post_question(self.question_data(correct="4"))
        self.assertContains(response, "must be one of the options")
        self.assertEqual(Question.objects.count(), before)

    def test_question_order_clash_is_rejected_and_saves_nothing(self):
        self.web_login(self.owner)
        before_q, before_o = Question.objects.count(), Option.objects.count()
        response = self.post_question(self.question_data(order=1))
        self.assertContains(response, "already uses this order number")
        self.assertEqual(Question.objects.count(), before_q)
        self.assertEqual(Option.objects.count(), before_o)

    # ---- question edit ----
    def test_question_edit_keeps_own_order_but_rejects_another_questions(self):
        self.web_login(self.owner)
        other, _ = self.make_question(self.quiz, "Q2", order=2)
        url = reverse("web:question_edit", args=[self.question.id])

        ok = self.client.post(url, {"text": "Changed", "order": self.question.order})
        self.assertEqual(ok.status_code, 302)
        self.question.refresh_from_db()
        self.assertEqual(self.question.text, "Changed")

        clash = self.client.post(url, {"text": "Changed", "order": other.order})
        self.assertContains(clash, "already uses this order number")

    # ---- publish ----
    def test_publish_needs_post(self):
        self.web_login(self.owner)
        url = reverse("web:quiz_publish", args=[self.hidden_quiz.id])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.hidden_quiz.refresh_from_db()
        self.assertFalse(self.hidden_quiz.is_published)

    def test_owner_can_publish_and_unpublish(self):
        self.web_login(self.owner)
        publish = reverse("web:quiz_publish", args=[self.hidden_quiz.id])
        unpublish = reverse("web:quiz_unpublish", args=[self.hidden_quiz.id])
        self.client.post(publish)
        self.hidden_quiz.refresh_from_db()
        self.assertTrue(self.hidden_quiz.is_published)
        self.client.post(unpublish)
        self.hidden_quiz.refresh_from_db()
        self.assertFalse(self.hidden_quiz.is_published)

    def test_non_owner_cannot_change_publish_state(self):
        # student: hidden quiz -> 404; other instructor: visible quiz -> 403
        self.web_login(self.student)
        url = reverse("web:quiz_publish", args=[self.hidden_quiz.id])
        self.assertEqual(self.client.post(url).status_code, 404)

        self.client.logout()
        self.web_login(self.other_instructor)
        url = reverse("web:quiz_unpublish", args=[self.quiz.id])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.quiz.refresh_from_db()
        self.assertTrue(self.quiz.is_published)


class WebEnrollGateTests(WebTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.lesson = Lesson.objects.create(
            course=cls.course, title="Lesson one", content="body", order=1
        )

    # ---- enroll / unenroll ----
    def test_enroll_needs_post(self):
        self.web_login(self.other_student)
        url = reverse("web:course_enroll", args=[self.course.id])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertFalse(
            Enrollment.objects.filter(student=self.other_student, course=self.course).exists()
        )

    def test_student_can_enroll_once(self):
        self.web_login(self.other_student)
        url = reverse("web:course_enroll", args=[self.course.id])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("web:course_detail", args=[self.course.id]))
        self.client.post(url)  # second click must not create a duplicate
        count = Enrollment.objects.filter(
            student=self.other_student, course=self.course
        ).count()
        self.assertEqual(count, 1)

    def test_instructor_cannot_enroll(self):
        self.web_login(self.other_instructor)
        url = reverse("web:course_enroll", args=[self.course.id])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertFalse(Enrollment.objects.filter(student=self.other_instructor).exists())

    def test_student_cannot_enroll_in_draft_course(self):
        self.web_login(self.other_student)
        url = reverse("web:course_enroll", args=[self.draft_course.id])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_unenroll_needs_post_and_removes_enrollment(self):
        self.web_login(self.student)
        url = reverse("web:course_unenroll", args=[self.course.id])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(
            Enrollment.objects.filter(student=self.student, course=self.course).exists()
        )
        self.client.post(url)
        self.assertFalse(
            Enrollment.objects.filter(student=self.student, course=self.course).exists()
        )

    # ---- lessons ----
    def test_lesson_page_needs_enrollment(self):
        url = reverse("web:lesson_detail", args=[self.lesson.id])
        self.web_login(self.other_student)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.logout()
        self.web_login(self.student)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_owner_and_admin_can_read_lessons_without_enrolling(self):
        url = reverse("web:lesson_detail", args=[self.lesson.id])
        for user in (self.owner, self.admin):
            self.client.logout()
            self.web_login(user)
            with self.subTest(user=user.username):
                self.assertEqual(self.client.get(url).status_code, 200)

    # ---- course page content ----
    def test_not_enrolled_student_sees_gate_message_only(self):
        self.web_login(self.other_student)
        response = self.client.get(reverse("web:course_detail", args=[self.course.id]))
        self.assertContains(response, "Enroll in this course to read its lessons.")
        self.assertNotContains(response, "Lesson one")
        self.assertNotContains(response, "Live quiz")

    def test_enrolled_student_sees_lessons_and_only_published_quizzes(self):
        self.web_login(self.student)
        response = self.client.get(reverse("web:course_detail", args=[self.course.id]))
        self.assertContains(response, "Lesson one")
        self.assertContains(response, "Live quiz")
        self.assertNotContains(response, "Hidden quiz")

    def test_owner_sees_unpublished_quizzes_on_course_page(self):
        self.web_login(self.owner)
        response = self.client.get(reverse("web:course_detail", args=[self.course.id]))
        self.assertContains(response, "Live quiz")
        self.assertContains(response, "Hidden quiz")



class WebCourseFormTests(WebTestCase):
    def test_new_course_is_always_a_draft(self):
        self.web_login(self.owner)
        self.client.post(
            reverse("web:course_create"),
            {"title": "Sneaky", "description": "d", "is_published": "on"},
        )
        course = Course.objects.get(title="Sneaky")
        self.assertFalse(course.is_published)

    def test_edit_form_cannot_publish_a_course(self):
        self.web_login(self.owner)
        draft = self.make_course(self.owner, "Mine", False)
        self.client.post(
            reverse("web:course_edit", args=[draft.id]),
            {"title": "Mine", "description": "d", "is_published": "on"},
        )
        draft.refresh_from_db()
        self.assertFalse(draft.is_published)

    def test_edit_form_does_not_unpublish_a_course(self):
        self.web_login(self.owner)
        self.client.post(
            reverse("web:course_edit", args=[self.course.id]),
            {"title": "Pub", "description": "d"},
        )
        self.course.refresh_from_db()
        self.assertTrue(self.course.is_published)