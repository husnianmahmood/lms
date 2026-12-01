from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase
from django.test import override_settings

User = get_user_model()


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class BaseAPITestCase(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("t_admin", password="pass12345", role="admin")
        cls.owner = User.objects.create_user("t_owner", password="pass12345", role="instructor")
        cls.other_instructor = User.objects.create_user("t_inst2", password="pass12345", role="instructor")
        cls.student = User.objects.create_user("t_student", password="pass12345", role="student")
        cls.other_student = User.objects.create_user("t_student2", password="pass12345", role="student")

        for user in (cls.admin, cls.owner, cls.other_instructor, cls.student, cls.other_student):
            Token.objects.create(user=user)

    def login_as(self, user):
        token = Token.objects.get(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def logout_client(self):
        self.client.credentials()