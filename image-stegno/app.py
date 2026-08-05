"""
app.py
------
Application entry point. Creates the Flask app, registers the API
blueprint, and serves the page templates. No login, sessions, or database
are used anywhere in this application.
"""
from flask import Flask, render_template

from config import Config
from routes import api_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    app.register_blueprint(api_bp, url_prefix='/api')

    @app.route('/')
    def index():
        return render_template('index.html', active_page='home')

    @app.route('/hide')
    def hide_page():
        return render_template('hide.html', active_page='hide')

    @app.route('/extract')
    def extract_page():
        return render_template('extract.html', active_page='extract')

    @app.route('/about')
    def about_page():
        return render_template('about.html', active_page='about')

    @app.route('/help')
    def help_page():
        return render_template('help.html', active_page='help')

    @app.errorhandler(404)
    def not_found(_e):
        return render_template('index.html', active_page='home'), 404

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
