from flask import Flask

def create_app():
    app = Flask(__name__)
    app.secret_key = 'super secret key'

    from route import routes_bp
    from download import download_bp
    from exceldownload import excel_bp
    app.register_blueprint(routes_bp)
    app.register_blueprint(download_bp, url_prefix='/download')
    app.register_blueprint(excel_bp, url_prefix='/excel')

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=True)
