"""Run from the project root with port 8080 free."""

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path


def boot(env):
    p = subprocess.Popen([sys.executable, "start.py"], env=env)
    for i in range(80):
        if p.poll() is not None:
            raise RuntimeError("Server stopped")
        try:
            urllib.request.urlopen(
                "http://127.0.0.1:8080/api/health", timeout=1
            ).close()
            return p
        except OSError:
            time.sleep(0.2)
    p.terminate()
    raise TimeoutError("Startup timeout")


def shell(env, cmd):
    subprocess.run(
        [sys.executable, "manage.py", "shell", "-c", cmd], env=env, check=True
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        env = dict(
            os.environ,
            DATA_DIR=d,
            BIND="127.0.0.1",
            ADMIN_USER="admin",
            ALLOWED_HOSTS="127.0.0.1,localhost",
            HTTPS="0",
        )
        for k in ("ADMIN_PASSWORD", "SECRET_KEY"):
            env.pop(k, None)
        p = boot(env)
        try:
            shell(
                env,
                'from api.models import Game,User; from api.test_editor import sample; from api.game import now; Game.objects.create(owner=User.objects.first(),quiz=sample(),phase="question",deadline=now()+1300,started=now(),pin="123456")',
            )
            initial = Path(d, "initial-password").read_text()
        finally:
            p.terminate()
            p.wait(10)
        time.sleep(1.5)
        p = boot(env)
        try:
            time.sleep(0.3)
            shell(
                env,
                'from api.models import Game,User; from django.conf import settings;assert Game.objects.first().phase=="reveal";assert User.objects.get().check_password((settings.DATA/"initial-password").read_text().strip())',
            )
            assert Path(d, "initial-password").read_text() == initial
            print("Deadline and credentials persisted")
        finally:
            p.terminate()
            p.wait(10)
