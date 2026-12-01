from rest_framework.authtoken.models import Token

from .base import BaseAPITestCase, User


class StatusTests(BaseAPITestCase):
    def test_status_is_public(self):
        response = self.client.get("/api/status/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")


class RegisterTests(BaseAPITestCase):
    URL = "/api/register/"

    def valid_payload(self, **overrides):
        data = {"username": "newuser", "email": "new@example.com", "password": "Str0ng-Pass-9271"}
        data.update(overrides)
        return data

    def test_register_success(self):
        response = self.client.post(self.URL, self.valid_payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.data)
        user = User.objects.get(username="newuser")
        self.assertTrue(user.check_password("Str0ng-Pass-9271"))

    def test_register_always_creates_a_student(self):
        response = self.client.post(
            self.URL, self.valid_payload(username="sneaky", role="admin"), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="sneaky").role, "student")

    def test_register_duplicate_username(self):
        response = self.client.post(
            self.URL, self.valid_payload(username="t_student"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)

    def test_register_duplicate_email_is_case_insensitive(self):
        self.client.post(self.URL, self.valid_payload(), format="json")
        response = self.client.post(
            self.URL,
            self.valid_payload(username="another", email="NEW@Example.com"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_register_missing_fields(self):
        response = self.client.post(self.URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        for field in ("username", "email", "password"):
            self.assertIn(field, response.data)

    def test_register_weak_password_rejected(self):
        response = self.client.post(
            self.URL, self.valid_payload(password="12345678"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_register_invalid_email(self):
        response = self.client.post(
            self.URL, self.valid_payload(email="not-an-email"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_register_get_not_allowed(self):
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 405)


class LoginTests(BaseAPITestCase):
    URL = "/api/login/"

    def test_login_success_returns_token(self):
        response = self.client.post(
            self.URL, {"username": "t_student", "password": "pass12345"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["token"], Token.objects.get(user=self.student).key)

    def test_login_wrong_password(self):
        response = self.client.post(
            self.URL, {"username": "t_student", "password": "wrong"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.data)

    def test_login_unknown_user(self):
        response = self.client.post(
            self.URL, {"username": "nobody", "password": "pass12345"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_login_missing_fields(self):
        response = self.client.post(self.URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)
        self.assertIn("password", response.data)

    def test_two_logins_return_the_same_token(self):
        payload = {"username": "t_student", "password": "pass12345"}
        first = self.client.post(self.URL, payload, format="json")
        second = self.client.post(self.URL, payload, format="json")
        self.assertEqual(first.data["token"], second.data["token"])


class LogoutTests(BaseAPITestCase):
    URL = "/api/logout/"

    def test_logout_deletes_token(self):
        self.login_as(self.student)
        response = self.client.post(self.URL)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Token.objects.filter(user=self.student).exists())

    def test_logout_without_token(self):
        response = self.client.post(self.URL)
        self.assertEqual(response.status_code, 401)

    def test_old_token_stops_working_after_logout(self):
        self.login_as(self.student)
        self.client.post(self.URL)
        response = self.client.get("/api/me/")
        self.assertEqual(response.status_code, 401)

    def test_logout_with_garbage_token(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        response = self.client.post(self.URL)
        self.assertEqual(response.status_code, 401)


class MeTests(BaseAPITestCase):
    URL = "/api/me/"

    def test_me_requires_token(self):
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 401)

    def test_me_returns_expected_fields_only(self):
        self.login_as(self.owner)
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], "t_owner")
        self.assertEqual(response.data["role"], "instructor")
        self.assertEqual(
            set(response.data.keys()),
            {"id", "username", "email", "first_name", "last_name", "role"},
        )