from flask import Flask, jsonify, render_template_string, request
import logging
from logging.handlers import RotatingFileHandler
import os
import time
from collections import Counter
import threading
from functools import wraps

# =========================
# Metrics Class (Thread-Safe)
# =========================
class Metrics:
    def __init__(self):
        self.total_requests = 0
        self.total_errors = 0
        self.endpoint_usage = Counter()
        self._lock = threading.Lock()
    
    def increment_requests(self, endpoint):
        with self._lock:
            self.total_requests += 1
            self.endpoint_usage[endpoint] += 1
    
    def increment_errors(self):
        with self._lock:
            self.total_errors += 1
    
    def get_stats(self):
        with self._lock:
            return {
                'total_requests': self.total_requests,
                'total_errors': self.total_errors,
                'endpoint_usage': dict(self.endpoint_usage.most_common(5))
            }

# =========================
# Initialize App
# =========================
app = Flask(__name__)
metrics = Metrics()

# Create logs folder
if not os.path.exists('logs'):
    os.makedirs('logs')

# =========================
# Logging Setup
# =========================
def setup_logging():
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Avoid duplicate logs
    if logger.handlers:
        logger.handlers.clear()

    file_handler = RotatingFileHandler(
        'logs/app.log',
        maxBytes=5 * 1024 * 1024,
        backupCount=3
    )
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    ))

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    ))

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

setup_logging()
logger = logging.getLogger(__name__)

# =========================
# Metrics Decorator
# =========================
def track_metrics(endpoint_name):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            try:
                logger.info(f"Request to {endpoint_name}")
                metrics.increment_requests(endpoint_name)
                return f(*args, **kwargs)

            except Exception as e:
                logger.error(f"Error in {endpoint_name}: {str(e)}")
                metrics.increment_errors()
                return "Internal Server Error", 500
        return wrapper
    return decorator

# =========================
# Routes
# =========================
@app.route('/')
@track_metrics('/')
def home():
    return "✅ System Monitoring Project Running!"

@app.route('/error')
@track_metrics('/error')
def error():
    try:
        1 / 0
    except Exception as e:
        logger.error(f"Intentional error: {e}")
        metrics.increment_errors()
        return "✅ Error logged successfully!"

@app.route('/user/<name>')
@track_metrics('/user')
def user(name):
    logger.info(f"User {name} visited")
    return f"Hello {name}! 👋"

@app.route('/health')
@track_metrics('/health')
def health():
    return jsonify({
        "status": "healthy",
        "time": time.strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/dashboard')
@track_metrics('/dashboard')
def dashboard():
    stats = metrics.get_stats()

    html = """
    <html>
    <head>
        <title>Monitoring Dashboard</title>
        <style>
            body { font-family: Arial; background: #f4f4f4; padding: 20px; }
            .box { background: white; padding: 20px; margin: 10px 0; border-radius: 10px; }
            .green { background: #4CAF50; color: white; }
            .red { background: #f44336; color: white; }
        </style>
    </head>
    <body>
        <h1>🚀 System Monitoring Dashboard</h1>

        <div class="box green">
            <h2>Total Requests: {{ total_requests }}</h2>
        </div>

        <div class="box red">
            <h2>Total Errors: {{ total_errors }}</h2>
        </div>

        <h3>Top Endpoints</h3>
        {% for ep, count in endpoint_usage.items() %}
            <div class="box">{{ ep }} → {{ count }}</div>
        {% endfor %}

        <p>Updated: {{ time }}</p>
    </body>
    </html>
    """

    return render_template_string(html, **stats, time=time.strftime('%H:%M:%S'))

@app.route('/api/stats')
@track_metrics('/api/stats')
def api_stats():
    stats = metrics.get_stats()
    stats["time"] = time.strftime('%Y-%m-%d %H:%M:%S')
    return jsonify(stats)

# =========================
# Error Handlers
# =========================
@app.errorhandler(404)
def not_found(e):
    logger.warning(f"404: {request.url}")
    metrics.increment_errors()
    return "Page not found ❌", 404

@app.errorhandler(500)
def internal(e):
    logger.error(f"500 error: {e}")
    metrics.increment_errors()
    return "Internal error ❌", 500

# =========================
# Run App
# =========================
if __name__ == "__main__":
    print("🚀 Starting server...")
    app.run(debug=True)