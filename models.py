from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)

    # Dados básicos
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), unique=True, nullable=False)
    perfil = db.Column(db.String(10), nullable=False)  # admin | user
    ativo = db.Column(db.Boolean, default=True)

    # Controle de acesso
    primeiro_acesso = db.Column(db.DateTime)
    ultimo_acesso = db.Column(db.DateTime)

    # Termo de confidencialidade
    termo_aceito = db.Column(db.Boolean, default=False)
    termo_data_hora = db.Column(db.DateTime)
    termo_ip = db.Column(db.String(45))   # IPv4 ou IPv6
    termo_app = db.Column(db.String(100))

    def __repr__(self):
        return f"<User {self.nome} ({self.telefone})>"
