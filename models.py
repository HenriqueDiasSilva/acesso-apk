from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), unique=True, nullable=False)
    perfil = db.Column(db.String(10), nullable=False)

    termo_aceito = db.Column(db.Boolean, default=False)

    # 🔍 LOG DO TERMO
    termo_data_hora = db.Column(db.DateTime)
    termo_ip = db.Column(db.String(45))  # IPv4 ou IPv6
    termo_app = db.Column(db.String(100))

    primeiro_acesso = db.Column(db.DateTime)
    ultimo_acesso = db.Column(db.DateTime)
