import os, json, tempfile
from datetime import datetime, timezone, timedelta
import streamlit as st
from julgador_cobrap import processar_julgamento

st.set_page_config(page_title="Juiz Digital GRATANER", page_icon="🐦", layout="wide")

FUSO_BR = timezone(timedelta(hours=-3))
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
    return {"admin": {"nome": "Administrador GRATANER", "criatorio": "Criatorio GRATANER - Dracena/SP", "whatsapp": "-", "senha": SENHA_ADMIN, "data": "Sistema"}}

def salvar_usuarios(dados):
    with open(ARQ_USUARIOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

usuarios = carregar_usuarios()
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None

if st.session_state.usuario_logado is None:
    st.title("🔒 Juiz Digital GRATANER")
    st.caption("Acesso exclusivo para criadores cadastrados")
    aba_login, aba_cadastro = st.tabs(["🔑 Já sou cadastrado (Entrar)", "📝 Novo Cadastro de Criador"])
    with aba_login:
        l_user = st.text_input("Usuário:", key="l_user").strip().lower()
        l_pass = st.text_input("Sua Senha Individual:", type="password", key="l_pass")
        if st.button("Entrar no Sistema", type="primary", use_container_width=True):
            if l_user in usuarios and usuarios[l_user]["senha"] == l_pass:
                st.session_state.usuario_logado = l_user
                st.rerun()
            else:
                st.error("Usuário ou senha inválidos.")
    with aba_cadastro:
        c_nome = st.text_input("Nome Completo *:")
        c_criatorio = st.text_input("Criatório / Cidade *:")
        c_whats = st.text_input("WhatsApp (com DDD) *:")
        c_user = st.text_input("Usuário de Acesso (ex: joaosilva) *:").strip().lower()
        c_senha = st.text_input("Crie sua Senha Individual *:", type="password")
        c_convite = st.text_input("Código de Convite GRATANER *:", type="password")
        if st.button("Concluir Cadastro e Acessar", type="primary", use_container_width=True):
            if not (c_nome and c_criatorio and c_whats and c_user and c_senha):
                st.warning("Preencha todos os campos obrigatórios (*).")
            elif c_convite != CODIGO_CONVITE:
                st.error("Código de Convite inválido.")
            elif c_user in usuarios:
                st.error("Este usuário já existe. Escolha outro.")
            else:
                usuarios[c_user] = {"nome": c_nome.strip(), "criatorio": c_criatorio.strip(), "whatsapp": c_whats.strip(), "senha": c_senha, "data": datetime.now(FUSO_BR).strftime("%d/%m/%Y %H:%M")}
                salvar_usuarios(usuarios)
                st.session_state.usuario_logado = c_user
                st.rerun()
    st.stop()

dados_user = usuarios[st.session_state.usuario_logado]
col_t1, col_t2 = st.columns([5, 1])
with col_t1:
    st.title("🐦 Juiz Digital GRATANER")
    st.caption(f"Criador: **{dados_user['nome']}** | {dados_user['criatorio']}")
with col_t2:
    if st.button("Sair"):
        st.session_state.usuario_logado = None
        st.rerun()

if st.session_state.usuario_logado == "admin":
    with st.expander("👥 Painel Administrativo: Criadores Cadastrados", expanded=False):
        for u_id, info in usuarios.items():
            st.write(f"- **{info['nome']}** (`{u_id}`) | {info['criatorio']} | WhatsApp: {info['whatsapp']} | {info['data']}")
        st.download_button("📥 Baixar Lista (.JSON)", data=json.dumps(usuarios, ensure_ascii=False, indent=2).encode("utf-8"), file_name="criadores_grataner.json", mime="application/json")

with st.expander("📋 Ficha de Inscrição da Ave", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        categoria = st.selectbox("Categoria:", ["Categoria A - Bicudo Classico Goiano", "Categoria B - Bicudo Classico Alta Mogiana", "Categoria C - Bicudo Canto Flauta (Melodia Livre)", "Curio Preto - Praia Grande Classico", "Curio Pardo - Praia Grande Classico"])
        anilha = st.text_input("Anilha:", placeholder="Ex: BR 12345")
    with col2:
        passaro = st.text_input("Nome da Ave:", value="Competidor GRATANER")
        proprietario = st.text_input("Proprietário / Criatório:", value=f"{dados_user['nome']} - {dados_user['criatorio']}")

st.subheader("🎙️ Enviar ou Gravar Canto para Avaliação")
aba1, aba2 = st.tabs(["📁 Enviar Arquivo (.WAV / .MP3 / .OGG)", "🎤 Gravar Direto pelo Microfone"])
arquivo_audio, nome_origem = None, "audio_gravado.wav"

with aba1:
    up = st.file_uploader("Escolha o áudio:", type=["wav", "mp3", "ogg", "m4a"])
    if up is not None:
        arquivo_audio, nome_origem = up.read(), up.name

with aba2:
    gravacao = st.audio_input("Clique no microfone para gravar ao vivo:")
    if gravacao is not None:
        arquivo_audio, nome_origem = gravacao.read(), "gravacao_ao_vivo.wav"

if arquivo_audio is not None:
    st.audio(arquivo_audio)
    if st.button("⚖️ INICIAR JULGAMENTO OFICIAL GRATANER", type="primary", use_container_width=True):
        with st.spinner("Analisando notas, obrigatórias, repetições e voz... Aguarde."):
            ext = os.path.splitext(nome_origem)[1] or ".wav"
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(arquivo_audio)
                caminho_tmp = tmp.name
            try:
                ficha = {"categoria": categoria, "passaro": passaro.strip() or "Sem_Nome", "anilha": anilha.strip() or "Nao informada", "proprietario": proprietario.strip() or dados_user["nome"]}
                sumula_txt, _ = processar_julgamento(caminho_tmp, ficha)
                st.success("✅ Julgamento concluído com sucesso!")
                st.text_area("📄 Súmula Oficial Completa:", value=sumula_txt, height=520)
                st.download_button("📥 Baixar Súmula Oficial (.TXT)", data=sumula_txt.encode("utf-8"), file_name=f"sumula_GRATANER_{ficha['passaro'].replace(' ', '_')}.txt", mime="text/plain", use_container_width=True)
            except Exception as e:
                st.error(f"Erro ao processar o áudio: {e}")
            finally:
                if os.path.exists(caminho_tmp):
                    os.remove(caminho_tmp)
