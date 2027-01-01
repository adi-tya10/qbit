import functools
import io
import json
import uuid

from django.conf import settings
from django.contrib import auth
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from PIL import Image as Photo

from .models import Image, Quiz


def limit(req, kind, n):
    """Atomic per-IP counters in the one local Django worker."""
    key = f"buzz:{kind}:{req.META['REMOTE_ADDR']}"
    for _ in range(2):
        if cache.add(key, 1, timeout=60):
            return False
        try:
            return cache.incr(key) > n
        except ValueError:
            # The old window expired between add and increment.
            continue
    return True


def fail(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def host_user():
    return auth.get_user_model().objects.filter(is_staff=True).order_by("id").first()


def api(methods, private=True):
    def decorate(fn):
        @functools.wraps(fn)
        def call(req, *a, **kw):
            if req.method not in methods.split():
                return fail("Method not allowed", 405)
            if private and not req.user.is_staff:
                owner = host_user()
                if not owner:
                    return fail("Host account not initialized", 503)
                req.user = owner
            try:
                req.payload = {}
                if req.method in ["PUT", "POST"] and not (
                    req.content_type or ""
                ).startswith("multipart/"):
                    req.payload = json.loads(req.body or b"{}")
                    if not isinstance(req.payload, dict):
                        return fail("Expected an object")
                resp = fn(req, *a, **kw)
                if not isinstance(resp, HttpResponse):
                    resp = JsonResponse(resp, safe=False)
                resp["Cache-Control"] = "no-store"
                return resp
            except (
                ValueError,
                KeyError,
                TypeError,
                OverflowError,
                RecursionError,
                UnicodeError,
            ):
                return fail("Invalid request")

        return call

    return decorate


@api("GET HEAD", False)
def health(req):
    with connection.cursor() as c:
        c.execute("select 1")
    return {"ready": True}


@api("GET POST DELETE", False)
def account(req):
    if req.method == "POST":
        if limit(req, "login", 10):
            return fail("Wait one minute", 429)
        username, password = req.payload["username"], req.payload["password"]
        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or len(username) > 150
            or len(password) > 256
        ):
            return fail("Check your credentials")
        user = auth.authenticate(req, username=username, password=password)
        if not user or not user.is_staff:
            return fail("Check your login details", 401)
        auth.login(req, user)
    if req.method == "DELETE":
        auth.logout(req)
    owner = req.user if req.user.is_staff else host_user()
    return {
        "user": owner.username if owner else None,
        "csrf": get_token(req),
    }


def valid(body, owner):
    def label(v, n):
        return (
            isinstance(v, str) and 0 < len(v.strip()) and len(v) <= n and "\0" not in v
        )

    if (
        set(body) != {"title", "questions", "speed"}
        or not label(body["title"], 100)
        or type(body["speed"]) != bool
    ):
        return False
    if not isinstance(body["questions"], list) or not body["questions"]:
        return False
    for q in body["questions"]:
        if (
            not isinstance(q, dict)
            or set(q) != {"text", "options", "correct", "marks", "seconds", "image"}
            or not label(q["text"], 500)
        ):
            return False
        opts = q["options"]
        if (
            not isinstance(opts, list)
            or not 2 <= len(opts) <= 4
            or not all(label(x, 180) for x in opts)
        ):
            return False
        if (
            not isinstance(q["correct"], list)
            or not q["correct"]
            or not all(type(i) == int and 0 <= i < len(opts) for i in q["correct"])
            or len(set(q["correct"])) != len(q["correct"])
        ):
            return False
        if (
            type(q["marks"]) != int
            or not 1 <= q["marks"] <= 1000000
            or type(q["seconds"]) != int
            or not 1 <= q["seconds"] <= 600
        ):
            return False
        if q["image"] is not None and (
            not isinstance(q["image"], str)
            or not Image.objects.filter(owner=owner, pk=uuid.UUID(q["image"])).exists()
        ):
            return False
    return True


def pack(q):
    return dict(id=q.id, version=q.version, updated=q.updated.isoformat(), **q.body)


@api("GET POST")
def library(req):
    if req.method == "GET":
        return [
            pack(q) for q in Quiz.objects.filter(owner=req.user).order_by("-updated")
        ]
    if not valid(req.payload, req.user):
        return fail("Check questions, options, correct answers and limits")
    return pack(Quiz.objects.create(owner=req.user, body=req.payload))


@api("GET PUT DELETE")
def quiz(req, id):
    q = get_object_or_404(Quiz, owner=req.user, id=id)
    if req.method == "DELETE":
        q.delete()
        return {}
    if req.method == "PUT":
        from django.utils.timezone import now

        version = req.payload.pop("version")
        if not valid(req.payload, req.user) or type(version) != int:
            return fail("Check question fields")
        if not Quiz.objects.filter(pk=id, owner=req.user, version=version).update(
            body=req.payload, version=version + 1, updated=now()
        ):
            return fail("Changed in another tab. Reload before editing.", 409)
        q.refresh_from_db()
    return pack(q)


@api("POST")
def upload(req):
    f = req.FILES["file"]
    if f.size > 5 * 1024**2:
        return fail("Image exceeds 5 MB")
    try:
        with Photo.open(f, formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 16000000:
                return fail("Image exceeds 16 MP")
            im.thumbnail((1600, 1000))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=86)
    except (OSError, Photo.DecompressionBombError, ValueError):
        return fail("Use a JPG, PNG or WebP image")
    return {"id": str(Image.objects.create(owner=req.user, data=buf.getvalue()).id)}


@api("GET")
def photo(req, id):
    return HttpResponse(
        get_object_or_404(Image, id=id, owner=req.user).data, content_type="image/jpeg"
    )


def _base_url(req):
    scheme = "https" if settings.SESSION_COOKIE_SECURE else req.scheme
    return f"{scheme}://{req.get_host()}"


def robots_txt(req):
    base = _base_url(req)
    body = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /ws/",
            "Disallow: /studio",
            "Disallow: /host/",
            "Disallow: /play/",
            "Disallow: /reports",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    resp = HttpResponse(body, content_type="text/plain; charset=utf-8")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


def sitemap_xml(req):
    from datetime import date

    base = _base_url(req)
    today = date.today().isoformat()
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{base}/</loc>\n"
        f"    <lastmod>{today}</lastmod>\n"
        "    <changefreq>weekly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    )
    resp = HttpResponse(body, content_type="application/xml; charset=utf-8")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


_INDEX_HTML = None
_INDEX_MTIME = None


def index(req):
    import html as html_lib
    import os

    global _INDEX_HTML, _INDEX_MTIME
    path = settings.BASE / "web/dist/index.html"
    mtime = path.stat().st_mtime_ns
    if _INDEX_HTML is None or _INDEX_MTIME != mtime:
        _INDEX_HTML = path.read_bytes()
        _INDEX_MTIME = mtime
    body = _INDEX_HTML
    verify = os.getenv("GOOGLE_SITE_VERIFICATION", "").strip()
    if verify:
        tag = (
            f'<meta name="google-site-verification" '
            f'content="{html_lib.escape(verify, quote=True)}" />'
        ).encode()
        body = body.replace(b"</head>", tag + b"\n  </head>", 1)
    # Ensure csrftoken cookie is set on page load so phones don't need an extra round-trip.
    get_token(req)
    response = HttpResponse(body, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    response["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws: wss:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    if req.path.startswith(("/studio", "/host/", "/play/", "/reports")):
        response["X-Robots-Tag"] = "noindex, nofollow"
    return response
