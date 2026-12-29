"""Private WordPress fixture. No request leaves the Docker lab or touches a user site."""
import json
import os
import secrets
import socket
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "core/api"
HOST = "wp-fixture.test"
SITE = "https://" + HOST
LOOPBACK = "127.0.0.1"
WORDPRESS = "wordpress:6.8.3-php8.3-apache"
MARIA = "mariadb:11.4"


def docker(*args, data=None, check=True, **env):
    return subprocess.run(
        ["docker", *args],
        env={**os.environ, **env},
        check=check,
        capture_output=True,
        input=data,
        text=True,
        encoding="utf8",
        timeout=600,
    ).stdout.strip()


def local_port(cid, port):
    address = docker("port", cid, str(port))
    host, number = address.rsplit(":", 1)
    if host != LOOPBACK:
        raise RuntimeError("Refusing a non-loopback container")
    return int(number)


@contextmanager
def source(posts=10_000, pages=500):
    if not (posts >= 12 and 12 <= pages <= 500 and posts + pages <= 100_000):
        raise ValueError("Use 12 or more posts and 12–500 pages, at most 100,000 items in total")
    with ExitStack() as stack:
        net = docker("network", "create", "wp-lab-" + secrets.token_hex(8))
        stack.callback(docker, "network", "rm", net, check=False)

        def start(image, *command, ports=(), flags=(), **env):
            cid = docker(
                "run",
                "-d",
                "--network",
                net,
                *flags,
                *(item for port in ports for item in ("-p", f"{LOOPBACK}::{port}")),
                *(item for key in env for item in ("-e", key)),
                image,
                *command,
                **env,
            )
            stack.callback(docker, "rm", "-fv", cid, check=False)
            return cid

        password = secrets.token_hex(24)
        db = start(
            MARIA,
            "--innodb-flush-log-at-trx-commit=2",
            "--skip-log-bin",
            flags=("--network-alias", "maria", "--tmpfs", "/var/lib/mysql:rw,size=1024m"),
            MARIADB_ROOT_PASSWORD=secrets.token_hex(24),
            MARIADB_USER="lab",
            MARIADB_PASSWORD=password,
            MARIADB_DATABASE="wordpress",
            MARIADB_INITDB_SKIP_TZINFO="1",
        )
        print("Starting WordPress and MariaDB", flush=True)
        wp = start(
            WORDPRESS,
            ports=(80,),
            MDHAPS_FIXTURE="wordpress-lab",
            LAB_POSTS=str(posts),
            LAB_PAGES=str(pages),
            WORDPRESS_DB_HOST="maria",
            WORDPRESS_DB_USER="lab",
            WORDPRESS_DB_PASSWORD=password,
            WORDPRESS_CONFIG_EXTRA=(
                "$_SERVER['HTTPS']='on';"
                f"define('WP_HOME','{SITE}'); define('WP_SITEURL','{SITE}');"
                "define('DISABLE_WP_CRON',true); define('WP_HTTP_BLOCK_EXTERNAL',true);"
                "define('WP_AUTO_UPDATE_CORE',false);"
            ),
        )
        redis_password = secrets.token_hex(24)
        redis = start(
            "redis:7-alpine",
            "sh",
            "-ec",
            'exec redis-server --requirepass "$REDIS_PASSWORD"',
            ports=(6379,),
            REDIS_PASSWORD=redis_password,
        )
        docker(
            "exec",
            db,
            "sh",
            "-ec",
            "for i in $(seq 1 300); do healthcheck.sh --connect --innodb_initialized && exit 0; "
            "sleep 1; done; exit 1",
        )
        docker(
            "exec",
            wp,
            "sh",
            "-ec",
            "for i in $(seq 1 240); do test -s wp-config.php && exit 0; sleep 1; done; exit 1",
        )
        docker(
            "cp",
            str(API / "app/api/mdhaps-ownership.php"),
            wp + ":/var/www/html/wp-content/plugins/",
        )
        print("Installing demo data", flush=True)
        fixture = Source(wp, local_port(wp, 80), local_port(redis, 6379), redis_password)
        result = fixture.php(Path(__file__).with_name("wordpress_seed.php").read_text("utf8"))
        print(result.splitlines()[-1], flush=True)
        yield fixture


class Source:
    def __init__(self, wp, port, redis, password=""):
        self.wp, self.port, self.redis = wp, port, redis
        self.auth = f":{password}@" if password else ""
        self.fail_at = 0
        self.requests = 0

    def php(self, code):
        return docker("exec", "-i", "-u", "www-data", self.wp, "php", data=code)

    def command(self, code):
        return self.php(
            "<?php $_SERVER['HTTP_HOST']='wp-fixture.test';$_SERVER['REQUEST_URI']='/';"
            "require '/var/www/html/wp-load.php';" + code
        )

    def publish(self, token):
        if not (len(token) == 43 and token.replace("-", "").replace("_", "").isalnum()):
            raise ValueError("Bad challenge")
        self.command(
            "set_transient('mdhaps_ownership_v1', ['proof'=>"
            + json.dumps(token)
            + ", 'expires'=>time()+900], 900);"
        )

    def revoke(self):
        self.command("MDHAPS_Ownership::revoke();")

    def edit(self):
        self.command(
            "$p=get_page_by_path('post-00001', OBJECT, 'post');"
            "if(!$p || !wp_update_post(['ID'=>$p->ID,'post_title'=>'Changed on WordPress'])) exit(1);"
        )

    @contextmanager
    def transport(self):
        """Substitute only the socket and virtual host resolution for the one test host.

        Real ownership, response headers, robots, JSON, image validation and quotas run.
        This fixture is an HTTP simulation, not a DNS, TLS or rate-limit test.
        """
        from app.services import domain_proof as proof, transfer_stage as stage

        def resolve(host, end):
            if host != HOST:
                raise AssertionError("Unexpected migration host")
            return LOOPBACK

        def stream(host, address, context, end):
            if host != HOST or address != LOOPBACK:
                raise AssertionError("Unexpected migration origin")
            self.requests += 1
            sock = socket.create_connection((LOOPBACK, self.port), timeout=proof._remaining(end))
            if self.requests == self.fail_at:
                sock.close()
                raise ConnectionResetError("Simulated network interruption")
            return sock

        begin, ticket = proof.Remote._begin, stage.RequestBudget._ticket

        def fast_begin(remote):
            remote._next = 0
            return begin(remote)

        async def fast_ticket(budget):
            # Advance just the per-host cooldown in this disposable Redis.
            await stage.client().delete(stage.STAGE_PREFIX + "host:" + budget.host_key)
            return await ticket(budget)

        with (
            patch.object(proof, "_resolve", resolve),
            patch.object(proof, "_open_tls", stream),
            patch.object(proof.Remote, "_begin", fast_begin),
            patch.object(stage.RequestBudget, "_ticket", fast_ticket),
        ):
            yield
