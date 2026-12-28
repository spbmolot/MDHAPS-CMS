"""Gunicorn configuration for production"""

import os

# Server socket
bind = f"{os.getenv('API_HOST', '0.0.0.0')}:{os.getenv('API_PORT', '8000')}"
backlog = 2048

# Worker processes
workers = int(os.getenv("API_WORKERS", "1"))
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 10000
max_requests_jitter = 1000
# Allow a cold worker to import dependencies on constrained Docker hosts.
timeout = int(os.getenv("API_WORKER_TIMEOUT", "180"))
keepalive = 2

# Logging
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Process naming
proc_name = "mdhaps-api"

# Server mechanics
daemon = False
pidfile = None
user = None
group = None
tmp_upload_dir = None

# SSL (если нужно)
# keyfile = None
# certfile = None


def on_starting(server):
    """Called just before the master process is initialized"""
    server.log.info("Starting MDHAPS API server")


def on_reload(server):
    """Called to recycle workers during a reload"""
    server.log.info("Reloading MDHAPS API")


def when_ready(server):
    """Called just after the server is started"""
    server.log.info("Gunicorn listening. Verify /api/health/ready before routing traffic.")


def on_exit(server):
    """Called just before exiting Gunicorn"""
    server.log.info("Shutting down MDHAPS API")
