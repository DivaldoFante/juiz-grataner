import os, tempfile
import streamlit as st
from julgador_cobrap import processar_julgamento

st.set_page_config(page_title="Juiz Digital GRATANER", page_icon="🐦", layout="centered")

SENHA_ACESSO = os.environ.get("SENHA_GRATANER", "GRATANER2026")

if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if not st.session_state.autenticado:
    st.title("🔒 Juiz Digital GRATANER")
    st.subheader("Acesso Restrito a Criadores Autorizados")
    senha_digitada = st.text_input("Digite a senha de acesso:", type="password")
    if st.button("Entrar no Sistema", type="primary"):
        if senha_digitada == SENHA_ACESSO:
            st.session_state.autenticado = True
            st.rerun()
        else:
            st.error("Senha incorreta. Solicite a senha ao administrador GRATANER.")
    st.stop()

st.title("🐦 Juiz Digital GRATANER")
st.caption("Sistema Inteligente de Avaliacao de Canto de Bicudo (Goiano, Alta Mogiana e Flauta)")

with st.expander("📋 Ficha de Inscricao do Passaro", expanded=True):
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
        passaro = st.text_input("Nome do Passaro:", value="Bicudo Competidor")
        proprietario = st.text_input("Proprietario / Criatorio:", placeholder="Ex: Criatorio GRATANER")

st.subheader("🎙️ Enviar ou Gravar Canto para Avaliacao")
aba1, aba2 = st.tabs(["📁 Enviar Arquivo (.WAV / .MP3 / .OGG)", "🎤 Gravar Direto pelo Microfone"])

arquivo_audio = None
nome_origem = "audio_gravado.wav"

with aba1:
    up = st.file_uploader("Escolha o audio do celular ou computador:", type=["wav", "mp3", "ogg", "m4a"])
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
                    "proprietario": proprietario.strip() or "Nao informado"
                }
                sumula_txt, _ = processar_julgamento(caminho_tmp, ficha)
                st.success("✅ Julgamento concluido com sucesso!")
                st.code(sumula_txt, language="text")
                st.download_button(
                    label="📥 Baixar Sumula Oficial (.TXT)",
                    data=sumula_txt.encode("utf-8"),
                    file_name=f"sumula_GRATANER_{ficha['passaro'].replace(' ', '_')}.txt",
                    mime="text/plain",
                    use_container_width=True
                )
            except Exception as e:
                st.error(f"Erro ao processar o audio: {e}")
            finally:
                if os.path.exists(caminho_tmp):
                    os.remove(caminho_tmp)
