import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash, abort
from werkzeug.utils import secure_filename, safe_join
from supabase import create_client, Client
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# ==========================
# CONFIGURAÇÃO
# ==========================

# 1) Defina BASE_DIR antes de usar
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "rastreagro_secret_key")

# 2) No Vercel, escreva em /tmp (filesystem não é persistente)
UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "/tmp/uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Configuração do Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL e SUPABASE_KEY devem estar definidos no arquivo .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ==========================
# DADOS INICIAIS
# ==========================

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

def list_uploaded_files():
    folder = app.config["UPLOAD_FOLDER"]
    try:
        names = os.listdir(folder)
    except FileNotFoundError:
        return []

    files = []
    for name in names:
        full = os.path.join(folder, name)
        if os.path.isfile(full):
            files.append(name)

    files.sort()
    return files

# ==========================
# INIT DB + CARGA INICIAL
# ==========================
@app.before_request
def init_db():
    if not hasattr(app, '_db_init'):
        try:
            for u in USUARIOS_INICIAIS:
                # Verificar se usuário já existe
                response = supabase.table('users').select('*').eq('telefone', u["telefone"]).execute()

                if not response.data:
                    # Inserir usuário se não existir
                    supabase.table('users').insert({
                        'nome': u["nome"],
                        'telefone': u["telefone"],
                        'perfil': u["perfil"],
                        'ativo': True
                    }).execute()

            app._db_init = True
        except Exception as e:
            print(f"Erro ao inicializar usuários: {e}")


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

        # Buscar usuário ativo no Supabase
        response = supabase.table('users').select('*').eq('telefone', telefone).eq('ativo', True).execute()

        if not response.data:
            flash("Usuário não autorizado ou desativado")
            return render_template('login.html')

        user = response.data[0]
        agora = datetime.now().isoformat()

        # Atualizar acessos
        update_data = {'ultimo_acesso': agora}
        if not user.get('primeiro_acesso'):
            update_data['primeiro_acesso'] = agora

        supabase.table('users').update(update_data).eq('id', user['id']).execute()

        session['user_id'] = user['id']

        if not user.get('termo_aceito'):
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

    # Buscar usuário
    response = supabase.table('users').select('*').eq('id', session['user_id']).execute()

    if not response.data:
        return redirect(url_for('login'))

    user = response.data[0]

    if request.method == 'POST':
        supabase.table('users').update({
            'termo_aceito': True,
            'termo_data_hora': datetime.now().isoformat(),
            'termo_ip': get_ip(),
            'termo_app': 'RASTREAGRO – APP v1.0'
        }).eq('id', user['id']).execute()

        return redirect(url_for('dashboard'))

    return render_template('termo.html', usuario=user)


# ==========================
# DASHBOARD
# ==========================
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # Buscar usuário
    response = supabase.table('users').select('*').eq('id', session['user_id']).execute()

    if not response.data:
        return redirect(url_for('login'))

    user = response.data[0]

    if user['perfil'] == 'admin':
        return redirect(url_for('admin'))

    # Buscar arquivos
    files = list_uploaded_files()

    return render_template('user.html', files=files)


# ==========================
# ADMIN
# ==========================
@app.route('/admin')
def admin():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    # Buscar usuário admin
    response = supabase.table('users').select('*').eq('id', user_id).execute()

    if not response.data or response.data[0]['perfil'] != 'admin':
        return redirect(url_for('login'))

    # Buscar todos os usuários
    usuarios_response = supabase.table('users').select('*').execute()
    usuarios = usuarios_response.data if usuarios_response.data else []

    files = list_uploaded_files()

    return render_template('admin.html', usuarios=usuarios, files=files)


# ==========================
# CADASTRAR USUÁRIO
# ==========================
@app.route('/cadastrar_usuario', methods=['POST'])
def cadastrar_usuario():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    # Verificar se é admin
    response = supabase.table('users').select('*').eq('id', user_id).execute()
    if not response.data or response.data[0]['perfil'] != 'admin':
        return redirect(url_for('login'))

    nome = request.form.get('nome')
    telefone = request.form.get('telefone')
    perfil = request.form.get('perfil')

    # Verificar se telefone já existe
    existing = supabase.table('users').select('*').eq('telefone', telefone).execute()
    if existing.data:
        flash("Telefone já cadastrado")
        return redirect(url_for('admin'))

    # Inserir novo usuário
    supabase.table('users').insert({
        'nome': nome,
        'telefone': telefone,
        'perfil': perfil,
        'ativo': True
    }).execute()

    flash("Usuário cadastrado com sucesso")
    return redirect(url_for('admin'))


# ==========================
# ATIVAR / DESATIVAR
# ==========================
@app.route('/toggle_usuario/<int:toggle_user_id>', methods=['POST'])
def toggle_usuario(toggle_user_id):
    admin_id = session.get('user_id')
    if not admin_id:
        return redirect(url_for('login'))

    # Verificar se é admin
    response = supabase.table('users').select('*').eq('id', admin_id).execute()
    if not response.data or response.data[0]['perfil'] != 'admin':
        return redirect(url_for('login'))

    # Buscar usuário a ser toggleado
    usuario_response = supabase.table('users').select('*').eq('id', toggle_user_id).execute()

    if not usuario_response.data:
        flash("Usuário não encontrado")
        return redirect(url_for('admin'))

    usuario = usuario_response.data[0]

    if usuario['perfil'] == 'admin':
        flash("Administradores não podem ser desativados")
        return redirect(url_for('admin'))

    # Toggle ativo
    novo_status = not usuario['ativo']
    supabase.table('users').update({'ativo': novo_status}).eq('id', toggle_user_id).execute()

    flash(f"Usuário {usuario['nome']} {'ativado' if novo_status else 'desativado'}")
    return redirect(url_for('admin'))

    admin_id = session.get('user_id')
    if not admin_id:
        return redirect(url_for('login'))

    # Verificar se é admin
    response = supabase.table('users').select('*').eq('id', admin_id).execute()
    if not response.data or response.data[0]['perfil'] != 'admin':
        return redirect(url_for('login'))

    file = request.files.get('file')
    if not file or file.filename == '':
        flash("Nenhum arquivo selecionado")
        return redirect(url_for('admin'))

    filename = secure_filename(file.filename)
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    # Inserir registro do arquivo
    supabase.table('files').insert({'filename': filename}).execute()

    flash("Arquivo enviado com sucesso")
    return redirect(url_for('admin'))


# ==========================
# DOWNLOAD
# ==========================
@app.route("/download/<path:filename>")
def download(filename):
    if "user_id" not in session:
        return redirect(url_for("login"))

    base = app.config["UPLOAD_FOLDER"]
    full_path = safe_join(base, filename)

    if not full_path or not os.path.isfile(full_path):
        abort(404)

    return send_from_directory(base, filename, as_attachment=True)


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