from flask import Flask
from app.config.config import Config
from app.controllers.api_controller import api_bp
from app.controllers.product_controller import product_bp
from app.database import init_db

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    init_db(app.config['DATABASE_PATH'])
    
    # Enregistrement des blueprints
    app.register_blueprint(product_bp)
    app.register_blueprint(api_bp)
    
    return app 