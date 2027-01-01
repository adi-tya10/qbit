import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from PIL import Image

from .models import User


def sample(n=1):
    return {
        "title": "Quiz",
        "speed": False,
        "questions": [
            {
                "text": f"Question {i}",
                "options": ["A", "B"],
                "correct": [0],
                "image": None,
                "seconds": 15,
                "marks": 100,
            }
            for i in range(n)
        ],
    }


class Editor(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("editor", password="Quiz-Password")
        self.client.force_login(self.user)

    def test_access(self):
        # Single-host local studio allows unauthenticated access to default host.
        self.assertEqual(Client().get("/api/quizzes").status_code, 200)
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(
            c.post("/api/account", {}, content_type="application/json").status_code, 403
        )
        token = c.get("/api/account").json()["csrf"]
        self.assertEqual(
            c.post(
                "/api/account",
                dict(username="editor", password="Quiz-Password"),
                content_type="application/json",
                HTTP_X_CSRFTOKEN=token,
            ).json()["user"],
            "editor",
        )

    def test_boundaries(self):
        for k, v in [
            ("text", " "),
            ("options", ["", "A"]),
            ("options", ["a"]),
            ("options", ["a"] * 5),
            ("correct", []),
            ("correct", [1, 1]),
            ("correct", [2]),
            ("marks", True),
            ("seconds", 601),
            ("image", "x"),
        ]:
            data = sample()
            data["questions"][0][k] = v
            self.assertEqual(
                self.client.post(
                    "/api/quizzes", data, content_type="application/json"
                ).status_code,
                400,
            )

    def test_crud(self):
        data = sample(10)
        data["questions"][0]["correct"] = [1, 0]
        for i in range(2):
            q = self.client.post(
                "/api/quizzes", data, content_type="application/json"
            ).json()
        path = f"/api/quizzes/{q['id']}"
        data["version"] = 1
        data["questions"].reverse()
        self.assertEqual(
            self.client.put(path, data, content_type="application/json").json()[
                "version"
            ],
            2,
        )
        self.assertEqual(
            self.client.put(path, data, content_type="application/json").status_code,
            409,
        )
        self.assertEqual(self.client.get(path).json()["questions"], data["questions"])
        self.client.delete(path)
        self.assertEqual(len(self.client.get("/api/quizzes").json()), 1)

    def test_image(self):
        self.assertEqual(
            self.client.post(
                "/api/images", {"file": SimpleUploadedFile("bad.png", b"bad")}
            ).status_code,
            400,
        )
        b = io.BytesIO()
        Image.new("RGB", (10, 10)).save(b, "PNG")
        id = self.client.post(
            "/api/images", {"file": SimpleUploadedFile("a.png", b.getvalue())}
        ).json()["id"]
        self.assertEqual(
            self.client.get("/api/images/" + id)["Content-Type"], "image/jpeg"
        )

    def test_other_owner_and_invalid_input(self):
        id = self.client.post(
            "/api/quizzes", sample(), content_type="application/json"
        ).json()["id"]
        self.client.force_login(User.objects.create_superuser("other"))
        self.assertEqual(self.client.delete(f"/api/quizzes/{id}").status_code, 404)
        for raw in ["null", "[]", "{}", '{"bad"', '{"questions":null}']:
            self.assertEqual(
                self.client.post(
                    "/api/quizzes", raw, content_type="application/json"
                ).status_code,
                400,
            )
