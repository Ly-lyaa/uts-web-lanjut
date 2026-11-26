from flask import Flask, jsonify
from config import Config
from extensions import db
from controllers.api import api
from utils import error

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    app.register_blueprint(api, url_prefix="/api")

    @app.errorhandler(404)
    def not_found(_):
        return error("Endpoint tidak ditemukan", 404)

    @app.errorhandler(405)
    def method_not_allowed(_):
        return error("HTTP method tidak diizinkan", 405)

    @app.errorhandler(500)
    def internal_error(_):
        db.session.rollback()
        return error("Terjadi kesalahan internal server", 500)

    return app

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    print("IoT Device Monitoring API berjalan di http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
