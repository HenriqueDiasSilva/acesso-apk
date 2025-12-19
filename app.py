import os
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from datetime import datetime

# ==========================
# CONFIGURAÇÃO DO APP
# ==========================
app = Flask(__name__)
app.secret_key = "rastreagro_secret_key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Em produção (Vercel), usa /tmp para uploads e banco
# Em desenvolvimento, usa pastas locais
if os.environ.get('VERCEL'):
    UPLOAD_FOLDER = '/tmp/uploads'
    DATABASE_PATH = '/tmp/site.db'
else:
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
    perfil = db.Column(db.String(10), nullable=False)  # admin ou user

    termo_aceito = db.Column(db.Boolean, default=False)
    termo_data_hora = db.Column(db.DateTime)
    termo_ip = db.Column(db.String(45))
    termo_app = db.Column(db.String(100))

    primeiro_acesso = db.Column(db.DateTime)
    ultimo_acesso = db.Column(db.DateTime)

class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)

# Inicializa o banco antes da primeira requisição
@app.before_request
def init_db():
    if not hasattr(app, '_db_initialized'):
        with app.app_context():
            db.create_all()
        app._db_initialized = True

# ==========================
# FUNÇÕES AUXILIARES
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

        # Procura o usuário no banco
        user = User.query.filter_by(telefone=telefone).first()

        # Se não existir e for o admin fixo, cria automaticamente
        if not user and telefone == '63992107840':
            agora = datetime.now()
            user = User(
                nome='Administrador',
                telefone=telefone,
                perfil='admin',
                primeiro_acesso=agora,
                ultimo_acesso=agora
            )
            db.session.add(user)
            db.session.commit()

        # Se ainda não existir (telefone não cadastrado), bloqueia acesso
        if not user:
            flash("Telefone não cadastrado. Contate o administrador.")
            return render_template('login.html')

        # Atualiza primeiro e último acesso
        agora = datetime.now()
        if not user.primeiro_acesso:
            user.primeiro_acesso = agora
        user.ultimo_acesso = agora
        db.session.commit()

        session['user_id'] = user.id

        # Redireciona para o termo se ainda não aceitou
        if not user.termo_aceito:
            return redirect(url_for('termo'))

        return redirect(url_for('dashboard'))

    return render_template('login.html')

# ==========================
# TERMO DE CONFIDENCIALIDADE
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

    # Passa o usuário para o template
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
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])
    if user.perfil != 'admin':
        return redirect(url_for('dashboard'))

    usuarios = User.query.all()
    files = File.query.all()
    return render_template('admin.html', usuarios=usuarios, files=files)

# ==========================
# CADASTRAR USUÁRIO
# ==========================
@app.route('/cadastrar_usuario', methods=['POST'])
def cadastrar_usuario():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    admin_user = User.query.get(session['user_id'])
    if admin_user.perfil != 'admin':
        return redirect(url_for('dashboard'))

    nome = request.form.get('nome')
    telefone = request.form.get('telefone')
    perfil = request.form.get('perfil')

    if not nome or not telefone or not perfil:
        flash("Todos os campos são obrigatórios")
        return redirect(url_for('admin'))

    if User.query.filter_by(telefone=telefone).first():
        flash("Telefone já cadastrado")
        return redirect(url_for('admin'))

    novo_user = User(nome=nome, telefone=telefone, perfil=perfil)
    db.session.add(novo_user)
    db.session.commit()

    flash("Usuário cadastrado com sucesso")
    return redirect(url_for('admin'))

# ==========================
# UPLOAD DE ARQUIVOS
# ==========================
@app.route('/upload', methods=['POST'])
def upload():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    admin_user = User.query.get(session['user_id'])
    if admin_user.perfil != 'admin':
        return redirect(url_for('dashboard'))

    file = request.files.get('file')
    if not file or file.filename == '':
        flash("Nenhum arquivo selecionado")
        return redirect(url_for('admin'))

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    db.session.add(File(filename=filename))
    db.session.commit()

    flash("Arquivo enviado com sucesso")
    return redirect(url_for('admin'))

# ==========================
# DOWNLOAD DE ARQUIVOS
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
