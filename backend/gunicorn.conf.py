"""Gunicorn settings tuned for a small firm: every staff member online at once, no queueing.
Override with environment variables: LLA_WORKERS, LLA_THREADS, LLA_BIND."""
import multiprocessing
import os

bind = os.environ.get('LLA_BIND', '0.0.0.0:8000')
workers = int(os.environ.get('LLA_WORKERS', max(2, min(multiprocessing.cpu_count() * 2 + 1, 5))))
threads = int(os.environ.get('LLA_THREADS', 4))   # 5 workers x 4 threads = 20 requests in flight
worker_class = 'gthread'
timeout = 60                 # document generation / uploads may take a few seconds
graceful_timeout = 30
keepalive = 5
max_requests = 2000          # recycle workers periodically; jitter avoids simultaneous restarts
max_requests_jitter = 200
limit_request_line = 4094
accesslog = '-'
errorlog = '-'
