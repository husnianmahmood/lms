# LMS API

A learning management system backend built with Django 6.1.3 and Django REST Framework 3.18.3. It uses token authentication, a SQLite database and function-based views. Three roles exist: admin, instructor and student. Instructors create courses with lessons and quizzes, and students enroll, read lessons and take quizzes.

## Setup (Windows PowerShell)

1. Clone the repository and open the folder.

```powershell
git clone https://github.com/husnianmahmood/lms.git
cd lms
```

2. Create and activate a virtual environment, then install the packages.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Create the database and an administrator account, then start the server.

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The API is served under http://127.0.0.1:8000/api/. Roles are set on each user in the Django admin site. Accounts created through the register endpoint are always students.

## Authentication

Send a POST request to /api/login/ with a username and password. The response contains a token. Every other request except status, register and login must carry the header `Authorization: Token <token>`. A request without a valid token gets a 401 response. Each user has one token, and logging out deletes it.

## Endpoints

All paths start with /api/.

| Path | Methods | Who can use it |
|---|---|---|
| status/ | GET | Anyone |
| register/ | POST | Anyone |
| login/ | POST | Anyone |
| logout/ | POST | Any logged-in user |
| me/ | GET | Any logged-in user |
| courses/ | GET, POST | Any logged-in user reads; admins and instructors create |
| courses/{id}/ | GET, PUT, PATCH, DELETE | Any logged-in user reads; the admin or the owning instructor changes |
| courses/{id}/lessons/ | GET, POST | Students need an enrollment to read; the admin or the owning instructor adds |
| lessons/{id}/ | GET, PUT, PATCH, DELETE | Same rules as the lesson list |
| courses/{id}/enroll/ | POST, DELETE | Students only |
| enrollments/ | GET | Students see their own, instructors see enrollments in their courses, admins see all |
| courses/{id}/quizzes/ | GET, POST | Students need an enrollment to read; the admin or the owning instructor adds |
| quizzes/{id}/ | GET, PUT, PATCH, DELETE | Students need an enrollment to read; the admin or the owning instructor changes |
| quizzes/{id}/questions/ | POST | The admin or the owning instructor |
| questions/{id}/ | PUT, PATCH, DELETE | The admin or the owning instructor |
| quizzes/{id}/submit/ | POST | Enrolled students |
| quizzes/{id}/result/ | GET | Students, for their own attempt |
| quizzes/{id}/attempts/ | GET | The admin or the owning instructor |

## Rules

Admins see every course. Instructors see published courses and their own drafts. Students see published courses only. An item the user may not see returns 404, and an action the user may see but not perform returns 403. Students must be enrolled in a course before they can read its lessons or quizzes, and an unenrolled student gets 403.

Only students can enroll, and a student can enroll in a course once. Lessons in a course need distinct order numbers, and so do questions in a quiz.

An unpublished quiz is visible only to the admin and the owning instructor. Those two users see which option is correct. Everyone else gets questions without the is_correct field. A question needs at least two options and exactly one correct option, and the options of an existing question cannot be changed through the API.

A student submits one answer for every question in a quiz. The server scores the attempt, and a second attempt on the same quiz returns 400. The result endpoint returns the score and a review that shows the correct option for each question.

## Tests

The suite has 276 tests and runs in about two seconds. It uses a temporary database, so it does not touch db.sqlite3.

```powershell
python manage.py test
```

| File in core/tests/ | Covers | Tests |
|---|---|---|
| test_auth.py | register, login, logout, me, status | 20 |
| test_courses.py | course visibility, create, update, delete | 33 |
| test_lessons.py | lesson access, enrollment gate, order rules | 52 |
| test_enrollment.py | enroll, unenroll, enrollment list per role | 28 |
| test_quizzes.py | quiz visibility, create, update, delete | 54 |
| test_questions.py | question and option validation, update, delete | 41 |
| test_attempts.py | submit, scoring, result, attempts list | 48 |

## Known limits

- Each user has one token. It does not expire, and requests are not rate limited.
- Email uniqueness is checked in the serializer only, without a database constraint.
- List endpoints are not paginated.
- There is no enrollment cap and no progress tracking. Admins and instructors cannot enroll or remove students through the API.
- Unpublishing a course gives its enrolled students a 404, and their enrollment rows stay.
- Two simultaneous enroll requests from one student can reach the database constraint and return a 500.
- The options of an existing question can be edited only in the admin site.
- A student cannot retake a quiz, and there is no way to reset an attempt.
- Deleting a question or option removes the matching answers, and the stored score stays unchanged.
- Quizzes support single-correct multiple choice only and have no time limit.
- The 404 response for a hidden quiz differs from the 404 response for a quiz id that does not exist.
- The attempts list shows scores only.
