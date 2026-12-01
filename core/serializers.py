
from django.contrib.auth import authenticate, get_user_model, password_validation
from rest_framework import serializers
from .models import Course, Lesson, Enrollment, Quiz, Option, Question, Attempt, Answer
from django.db import transaction



User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )
        return value

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
        trim_whitespace=False,
    )

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["username"],
            password=attrs["password"],
        )

        if user is None:
            raise serializers.ValidationError(
                "Invalid username or password.",
                code="authorization"
            )

        attrs["user"] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role"
        ]
        read_only_fields = fields


class CourseSerializer(serializers.ModelSerializer):
    instructor_username = serializers.CharField(
        source="instructor.username",
        read_only=True
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "instructor",
            "instructor_username",
            "is_published",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "instructor",
            "created_at",
            "updated_at"
        ]


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = [
            "id",
            "course",
            "title",
            "content",
            "order",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "course",
            "created_at",
            "updated_at"
        ]

    def validate(self, attrs):
        if self.instance is not None:
            # Update: use the lesson's existing course
            course = self.instance.course

            if "order" not in attrs:
                return attrs

            order = attrs["order"]

        else:
            # Create: course comes from serializer context
            course = self.context["course"]
            order = attrs.get(
                "order",
                Lesson._meta.get_field("order").default
            )

        # Check whether another lesson uses the same order
        clash = Lesson.objects.filter(
            course=course,
            order=order
        )

        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)

        if clash.exists():
            raise serializers.ValidationError({
                "order": (
                    f"Another lesson in this course already uses "
                    f"order {order}."
                )
            })

        return attrs


class EnrollmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enrollment
        fields = ["id", "student", "course", "enrolled_at"]
        read_only_fields = ["id", "student", "course", "enrolled_at"]



class QuizSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quiz
        fields = ["id", "course", "title", "description", "is_published", "created_at"]
        read_only_fields = ["course", "created_at"]




class OptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = ["id", "text", "is_correct"]


class StudentOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = ["id", "text"]


class QuestionSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, required=False)

    class Meta:
        model = Question
        fields = ["id", "quiz", "text", "order", "options"]
        read_only_fields = ["quiz"]

    def validate(self, attrs):
        if self.instance is None:
            quiz = self.context["quiz"]
            options = attrs.get("options")
            if not options or len(options) < 2:
                raise serializers.ValidationError(
                    {"options": "A question needs at least 2 options."}
                )
            correct = sum(1 for o in options if o.get("is_correct", False))
            if correct != 1:
                raise serializers.ValidationError(
                    {"options": "Exactly one option must be correct."}
                )
            order = attrs.get("order", 1)
        else:
            quiz = self.instance.quiz
            if "options" in attrs:
                raise serializers.ValidationError(
                    {"options": "Options cannot be changed here. Use the admin."}
                )
            order = attrs.get("order", self.instance.order)

        clash = Question.objects.filter(quiz=quiz, order=order)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError(
                {"order": f"Another question in this quiz already uses order {order}."}
            )
        return attrs

    def create(self, validated_data):
        options = validated_data.pop("options")
        with transaction.atomic():
            question = Question.objects.create(
                quiz=self.context["quiz"], **validated_data
            )
            Option.objects.bulk_create(
                [Option(question=question, **o) for o in options]
            )
        return question


class StudentQuestionSerializer(serializers.ModelSerializer):
    options = StudentOptionSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "text", "order", "options"]



class AnswerInputSerializer(serializers.Serializer):
    question = serializers.IntegerField()
    option = serializers.IntegerField()


class SubmitAttemptSerializer(serializers.Serializer):
    answers = AnswerInputSerializer(many=True)

    def validate_answers(self, answers):
        quiz = self.context["quiz"]
        questions = {q.id: q for q in quiz.questions.prefetch_related("options")}
        if not questions:
            raise serializers.ValidationError("This quiz has no questions.")

        seen = set()
        for a in answers:
            qid = a["question"]
            if qid in seen:
                raise serializers.ValidationError(
                    f"Question {qid} was answered more than once."
                )
            seen.add(qid)
            if qid not in questions:
                raise serializers.ValidationError(
                    f"Question {qid} is not part of this quiz."
                )
            option_ids = {o.id for o in questions[qid].options.all()}
            if a["option"] not in option_ids:
                raise serializers.ValidationError(
                    f"Option {a['option']} does not belong to question {qid}."
                )

        missing = sorted(set(questions) - seen)
        if missing:
            raise serializers.ValidationError(
                f"Please answer every question. Missing: {missing}."
            )
        return answers

    def save_attempt(self, student):
        quiz = self.context["quiz"]
        answers = self.validated_data["answers"]
        correct_ids = set(
            Option.objects.filter(question__quiz=quiz, is_correct=True)
            .values_list("id", flat=True)
        )
        score = sum(1 for a in answers if a["option"] in correct_ids)
        with transaction.atomic():
            attempt = Attempt.objects.create(
                student=student, quiz=quiz, score=score, total=len(answers)
            )
            Answer.objects.bulk_create(
                [
                    Answer(
                        attempt=attempt,
                        question_id=a["question"],
                        selected_option_id=a["option"],
                    )
                    for a in answers
                ]
            )
        return attempt


def attempt_result_data(attempt):
    answers = {a.question_id: a.selected_option_id for a in attempt.answers.all()}
    review = []
    for q in attempt.quiz.questions.prefetch_related("options"):
        if q.id not in answers:
            continue
        options = list(q.options.all())
        correct = next((o.id for o in options if o.is_correct), None)
        selected = answers[q.id]
        review.append(
            {
                "question": q.id,
                "text": q.text,
                "order": q.order,
                "options": StudentOptionSerializer(options, many=True).data,
                "selected_option": selected,
                "correct_option": correct,
                "is_correct": selected == correct,
            }
        )
    return {
        "id": attempt.id,
        "quiz": attempt.quiz_id,
        "score": attempt.score,
        "total": attempt.total,
        "submitted_at": attempt.submitted_at,
        "questions": review,
    }


class AttemptListSerializer(serializers.ModelSerializer):
    student_username = serializers.CharField(source="student.username", read_only=True)

    class Meta:
        model = Attempt
        fields = ["id", "student", "student_username", "score", "total", "submitted_at"]
