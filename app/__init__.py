from flask import Flask
from app.config.config import Config
from app.controllers.product_controller import product_bp

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Enregistrement des blueprints
    app.register_blueprint(product_bp)
    
    return app 