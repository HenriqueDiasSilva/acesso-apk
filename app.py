import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

# ==========================
# CONFIGURAÇÃO
# ==========================
app = Flask(__name__)
app.secret_key = "rastreagro_secret_key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
DATABASE_PATH = os.path.join(BASE_DIR, 'site.db')

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DATABASE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db = SQLAlchemy(app)

# ==========================
# MODELOS
# ==========================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), unique=True, nullable=False)
    perfil = db.Column(db.String(10), nullable=False)  # admin | user
    ativo = db.Column(db.Boolean, default=True)

    primeiro_acesso = db.Column(db.DateTime)
    ultimo_acesso = db.Column(db.DateTime)

    termo_aceito = db.Column(db.Boolean, default=False)
    termo_data_hora = db.Column(db.DateTime)
    termo_ip = db.Column(db.String(45))
    termo_app = db.Column(db.String(100))


class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)

USUARIOS_INICIAIS = [
    {"nome": "HENRIQUE ROMA TROVO", "telefone": "06598912121", "perfil": "user"},
    {"nome": "OSVALDO TROVO NETO", "telefone": "14450264819", "perfil": "user"},
    {"nome": "DANNILO DE ALMEIDA TROVO", "telefone": "85193860168", "perfil": "user"},
    {"nome": "PRISCYLLA BORGES FARIA TROVO", "telefone": "02339144124", "perfil": "user"},
    {"nome": "PAULO CESAR DE ALMEIDA TROVO", "telefone": "18646297896", "perfil": "user"},
    {"nome": "MARCO ANTÔNIO DE ALMEIDA TROVO", "telefone": "14450588800", "perfil": "user"},
    {"nome": "HENRIQUE DIAS", "telefone": "63984144070", "perfil": "admin"},
    {"nome": "JOÃO TIAGO ANTUNES", "telefone": "63984059440", "perfil": "admin"},
    {"nome": "VICTÓRIA LOCATELLI THEODORO DOS SANTOS", "telefone": "63992107840", "perfil": "admin"},
]

# ==========================
# INIT DB + CARGA INICIAL
# ==========================
@app.before_request
def init_db():
    if not hasattr(app, '_db_init'):
        db.create_all()

        for u in USUARIOS_INICIAIS:
            existe = User.query.filter_by(telefone=u["telefone"]).first()
            if not existe:
                db.session.add(User(
                    nome=u["nome"],
                    telefone=u["telefone"],
                    perfil=u["perfil"],
                    ativo=True
                ))
        db.session.commit()
        app._db_init = True


# ==========================
# FUNÇÕES AUX
# ==========================
def get_ip():
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0]
    return request.remote_addr


# ==========================
# LOGIN
# ==========================
@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        telefone = request.form.get('telefone')

        if not telefone:
            flash("Informe o telefone")
            return render_template('login.html')

        user = User.query.filter_by(telefone=telefone, ativo=True).first()

        if not user:
            flash("Usuário não autorizado ou desativado")
            return render_template('login.html')

        agora = datetime.now()
        if not user.primeiro_acesso:
            user.primeiro_acesso = agora
        user.ultimo_acesso = agora
        db.session.commit()

        session['user_id'] = user.id

        if not user.termo_aceito:
            return redirect(url_for('termo'))

        return redirect(url_for('dashboard'))

    return render_template('login.html')


# ==========================
# TERMO
# ==========================
@app.route('/termo', methods=['GET', 'POST'])
def termo():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])

    if request.method == 'POST':
        user.termo_aceito = True
        user.termo_data_hora = datetime.now()
        user.termo_ip = get_ip()
        user.termo_app = 'RASTREAGRO – APP v1.0'
        db.session.commit()
        return redirect(url_for('dashboard'))

    return render_template('termo.html', usuario=user)


# ==========================
# DASHBOARD
# ==========================
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])

    if user.perfil == 'admin':
        return redirect(url_for('admin'))

    files = File.query.all()
    return render_template('user.html', files=files)


# ==========================
# ADMIN
# ==========================
@app.route('/admin')
def admin():
    admin_user = User.query.get(session.get('user_id'))
    if not admin_user or admin_user.perfil != 'admin':
        return redirect(url_for('login'))

    usuarios = User.query.all()
    files = File.query.all()
    return render_template('admin.html', usuarios=usuarios, files=files)


# ==========================
# CADASTRAR USUÁRIO
# ==========================
@app.route('/cadastrar_usuario', methods=['POST'])
def cadastrar_usuario():
    admin_user = User.query.get(session.get('user_id'))
    if not admin_user or admin_user.perfil != 'admin':
        return redirect(url_for('login'))

    nome = request.form.get('nome')
    telefone = request.form.get('telefone')
    perfil = request.form.get('perfil')

    if User.query.filter_by(telefone=telefone).first():
        flash("Telefone já cadastrado")
        return redirect(url_for('admin'))

    db.session.add(User(nome=nome, telefone=telefone, perfil=perfil, ativo=True))
    db.session.commit()

    flash("Usuário cadastrado com sucesso")
    return redirect(url_for('admin'))


# ==========================
# ATIVAR / DESATIVAR
# ==========================
@app.route('/toggle_usuario/<int:user_id>', methods=['POST'])
def toggle_usuario(user_id):
    admin_user = User.query.get(session.get('user_id'))
    if not admin_user or admin_user.perfil != 'admin':
        return redirect(url_for('login'))

    usuario = User.query.get_or_404(user_id)

    if usuario.perfil == 'admin':
        flash("Administradores não podem ser desativados")
        return redirect(url_for('admin'))

    usuario.ativo = not usuario.ativo
    db.session.commit()

    flash(f"Usuário {usuario.nome} {'ativado' if usuario.ativo else 'desativado'}")
    return redirect(url_for('admin'))


# ==========================
# UPLOAD
# ==========================
@app.route('/upload', methods=['POST'])
def upload():
    admin_user = User.query.get(session.get('user_id'))
    if not admin_user or admin_user.perfil != 'admin':
        return redirect(url_for('login'))

    file = request.files.get('file')
    if not file or file.filename == '':
        flash("Nenhum arquivo selecionado")
        return redirect(url_for('admin'))

    filename = secure_filename(file.filename)
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    db.session.add(File(filename=filename))
    db.session.commit()

    flash("Arquivo enviado com sucesso")
    return redirect(url_for('admin'))


# ==========================
# DOWNLOAD
# ==========================
@app.route('/download/<filename>')
def download(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)


# ==========================
# LOGOUT
# ==========================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ==========================
# RUN
# ==========================
if __name__ == '__main__':
    app.run(debug=True)
