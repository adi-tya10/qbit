from django.urls import path, re_path

from . import lobby
from . import views as v
from .reports import report

urlpatterns = [
    path("robots.txt", v.robots_txt),
    path("sitemap.xml", v.sitemap_xml),
    path("api/reports/<uuid:gid>", report),
    path("api/reports/<uuid:gid>/csv", report, {"export": True}),
    path("api/games", lobby.games),
    path("api/games/<uuid:gid>", lobby.game_detail),
    path("api/join", lobby.join),
    path("api/health", v.health),
    path("api/account", v.account),
    path("api/quizzes", v.library),
    path("api/quizzes/<int:id>", v.quiz),
    path("api/images", v.upload),
    path("api/images/<uuid:id>", v.photo),
    re_path(r"^(?!api/|assets/).*", v.index),
]
