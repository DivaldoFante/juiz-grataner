import os, json, tempfile
from datetime import datetime
import streamlit as st
from julgador_cobrap import processar_julgamento

st.set_page_config(page_title="Juiz Digital GRATANER", page_icon="🐦", layout="wide")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARQ_USUARIOS = os.path.join(BASE_DIR, "criadores_cadastrados.json")
CODIGO_CONVITE = os.environ.get("CONVITE_GRATANER", "GRATANER2026")
SENHA_ADMIN = os.environ.get("ADMIN_GRATANER", "GRATANER2026")

def carregar_usuarios():
    if os.path.exists(ARQ_USUARIOS):
        try:
            with open(ARQ_USUARIOS, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "admin": {
            "nome": "Administrador GRATANER",
            "criatorio": "Criatorio GRATANER - Dracena/SP",
            "whatsapp": "-",
            "senha": SENHA_ADMIN,
            "data": "Sistema"
        }
    }

def salvar_usuarios(dados):
    with open(ARQ_USUARIOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

usuarios = carregar_usuarios()

if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None

# --- TELA DE LOGIN E CADASTRO OBRIGATORIO ---
if st.session_state.usuario_logado is None:
    st.title("🔒 Juiz Digital GRATANER")
    st.caption("Acesso exclusivo para criadores cadastrados")

    aba_login, aba_cadastro = st.tabs(["🔑 Já sou cadastrado (Entrar)", "📝 Novo Cadastro de Criador"])

    with aba_login:
        login_user = st.text_input("Usuário ou E-mail:", key="l_user").strip().lower()
        login_pass = st.text_input("Sua Senha Individual:", type="password", key="l_pass")
        if st.button("Entrar no Sistema", type="primary", use_container_width=True):
            if login_user in usuarios and usuarios[login_user]["senha"] == login_pass:
                st.session_state.usuario_logado = login_user
                st.rerun()
            else:
                st.error("Usuário ou senha inválidos.")

    with aba_cadastro:
        st.info("Preencha seus dados abaixo para criar sua senha individual de acesso.")
        c_nome = st.text_input("Nome Completo *:")
        c_criatorio = st.text_input("Nome do Criatório / Cidade *:")
        c_whats = st.text_input("WhatsApp (com DDD) *:")
        c_user = st.text_input("Crie um Usuário de Acesso (ex: joaosilva) *:").strip().lower()
        c_senha = st.text_input("Crie sua Senha Individual *:", type="password")
        c_convite = st.text_input("Código de Convite GRATANER (fornecido pelo administrador) *:", type="password")

        if st.button("Concluir Cadastro e Acessar", type="primary", use_container_width=True):
            if not (c_nome and c_criatorio and c_whats and c_user and c_senha):
                st.warning("Preencha todos os campos obrigatórios (*).")
            elif c_convite != CODIGO_CONVITE:
                st.error("Código de Convite inválido. Solicite o código ao administrador GRATANER.")
            elif c_user in usuarios:
                st.error("Este nome de usuário já está em uso. Escolha outro.")
            else:
                usuarios[c_user] = {
                    "nome": c_nome.strip(),
                    "criatorio": c_criatorio.strip(),
                    "whatsapp": c_whats.strip(),
                    "senha": c_senha,
                    "data": datetime.now().strftime("%d/%m/%Y %H:%M")
                }
                salvar_usuarios(usuarios)
                st.session_state.usuario_logado = c_user
                st.success("Cadastro realizado com sucesso!")
                st.rerun()
    st.stop()

# --- AREA LOGADA ---
dados_user = usuarios[st.session_state.usuario_logado]
col_top1, col_top2 = st.columns([4, 1])
with col_top1:
    st.title("🐦 Juiz Digital GRATANER")
    st.caption(f"Criador: **{dados_user['nome']}** | {dados_user['criatorio']}")
with col_top2:
    if st.button("Sair"):
        st.session_state.usuario_logado = None
        st.rerun()

# Painel exclusivo para voce (usuario admin) ver quem se cadastrou
if st.session_state.usuario_logado == "admin":
    with st.expander("👥 Painel Administrativo: Criadores Cadastrados", expanded=False):
        for u_id, info in usuarios.items():
            st.write(f"- **{info['nome']}** (`{u_id}`) | Criatório: {info['criatorio']} | WhatsApp: {info['whatsapp']} | Cadastro: {info['data']}")
        st.download_button(
            "📥 Baixar Lista de Criadores (.JSON)",
            data=json.dumps(usuarios, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="criadores_grataner.json",
            mime="application/json"
        )

with st.expander("📋 Ficha de Inscrição do Pássaro", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        categoria = st.selectbox(
            "Categoria:",
            [
                "Categoria A - Classico Goiano",
                "Categoria B - Classico Alta Mogiana",
                "Categoria C - Canto Flauta (Melodia Livre)"
            ]
        )
        anilha = st.text_input("Anilha:", placeholder="Ex: BR 12345")
    with col2:
        passaro = st.text_input("Nome do Pássaro:", value="Bicudo Competidor")
        proprietario = st.text_input("Proprietário / Criatório:", value=f"{dados_user['nome']} - {dados_user['criatorio']}")

st.subheader("🎙️ Enviar ou Gravar Canto para Avaliação")
aba1, aba2 = st.tabs(["📁 Enviar Arquivo (.WAV / .MP3 / .OGG)", "🎤 Gravar Direto pelo Microfone"])

arquivo_audio = None
nome_origem = "audio_gravado.wav"

with aba1:
    up = st.file_uploader("Escolha o áudio do celular ou computador:", type=["wav", "mp3", "ogg", "m4a"])
    if up is not None:
        arquivo_audio = up.read()
        nome_origem = up.name

with aba2:
    gravacao = st.audio_input("Clique no microfone abaixo para gravar o canto ao vivo:")
    if gravacao is not None:
        arquivo_audio = gravacao.read()
        nome_origem = "gravacao_ao_vivo.wav"

if arquivo_audio is not None:
    st.audio(arquivo_audio)
    if st.button("⚖️ INICIAR JULGAMENTO OFICIAL GRATANER", type="primary", use_container_width=True):
        with st.spinner("Analisando notas, obrigatórias, repetições e voz... Aguarde."):
            ext = os.path.splitext(nome_origem)[1] or ".wav"
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(arquivo_audio)
                caminho_tmp = tmp.name
            try:
                ficha = {
                    "categoria": categoria,
                    "passaro": passaro.strip() or "Sem_Nome",
                    "anilha": anilha.strip() or "Nao informada",
                    "proprietario": proprietario.strip() or dados_user["nome"]
                }
                sumula_txt, _ = processar_julgamento(caminho_tmp, ficha)
                st.success("✅ Julgamento concluído com sucesso!")
               st.text_area("📄 Súmula Oficial Completa:", value=sumula_txt, height=520)
                st.download_button(
                    label="📥 Baixar Súmula Oficial (.TXT)",
                    data=sumula_txt.encode("utf-8"),
                    file_name=f"sumula_GRATANER_{ficha['passaro'].replace(' ', '_')}.txt",
                    mime="text/plain",
                    use_container_width=True
                )
            except Exception as e:
                st.error(f"Erro ao processar o áudio: {e}")
            finally:
                if os.path.exists(caminho_tmp):
                    os.remove(caminho_tmp)
