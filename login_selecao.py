import streamlit as st  
# from pymongo import MongoClient  
import time 
import random  
import smtplib  
from email.mime.text import MIMEText  
from funcoes_auxiliares import (
    container_cinza,
    configurar_containers_cinza,
    conectar_mongo_ieb_selecao
)  
import bcrypt
import base64





# page_config layout wide
st.set_page_config(layout="wide")

configurar_containers_cinza()



##############################################################################################################
# CONEXÃO COM O BANCO DE DADOS (MONGODB)
###############################################################################################################


# Conecta ao banco de dados MongoDB usando função importada (com cache para otimizar desempenho)
db = conectar_mongo_ieb_selecao()

# Define a coleção a ser utilizada
col_pessoas = db["pessoas"]


##############################################################################################################
# FUNÇÕES AUXILIARES
##############################################################################################################


# Funções de navegação entre as áreas do sistema.
def voltar_para_home():

    paginas_home = {
        "admin": "home_admin",
        "equipe": "home_equipe",
        "avaliador": "home_avaliador"
    }

    tipo_usuario = st.session_state.get("tipo_usuario", "")

    st.session_state["pagina_atual"] = paginas_home.get(tipo_usuario)
    st.session_state.pop("edital_selecionado", None)

    st.rerun()


def voltar_para_edital():

    st.session_state["pagina_atual"] = "ver_projetos"

    st.rerun()


def validar_senha(senha: str) -> bool:
    """Valida se a senha tem pelo menos 8 caracteres, contém letras e números."""
    if len(senha) < 8:
        return False
    has_letter = any(c.isalpha() for c in senha)
    has_digit = any(c.isdigit() for c in senha)
    return has_letter and has_digit



def encontrar_usuario_por_email(pessoas, email_busca):
    usuario = pessoas.find_one({"e_mail": email_busca})
    if usuario:
        return usuario.get("nome_completo"), usuario  # Retorna o nome e os dados do usuário
    return None, None  # Caso não encontre


# Função para enviar um e_mail com código de verificação
def enviar_email(destinatario, codigo):
    # Dados de autenticação, retirados do arquivo secrets.toml
    remetente = st.secrets["senhas"]["endereco_email"]
    senha = st.secrets["senhas"]["senha_email"]

    # Conteúdo do e_mail
    assunto = f"Código de Verificação - IEB Seleção: {codigo}"
    corpo = f"""
    <html>
        <body>
            <p style='font-size: 1.5em;'>
                Seu código para redefinição é: <strong>{codigo}</strong>
            </p>
        </body>
    </html>
    """

    # Cria o e_mail formatado com HTML
    msg = MIMEText(corpo, "html", "utf-8")
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = destinatario

    # Tenta enviar o e_mail via SMTP seguro (SSL)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remetente, senha)
            server.sendmail(remetente, destinatario, msg.as_string())
        return True
    except Exception as e:
        st.error(f"Erro ao enviar e-mail: {e}")
        return False


##############################################################################################################
# CAIXA DE DIÁLOGO PARA PRIMEIRO ACESSO
##############################################################################################################

@st.dialog("Primeiro Acesso")
def primeiro_acesso_dialog():
    # Containers para esconder elementos
    container_email_codigo = st.empty()
    container_nova_senha = st.empty()

    # Variáveis de sessão
    st.session_state.setdefault("usuario_validado", False)
    st.session_state.setdefault("usuario_id", None)

    # --- FORMULÁRIO 1: Email + Código ---
    if not st.session_state.usuario_validado:
        with container_email_codigo.form("form_email_codigo", clear_on_submit=False):
            email_input = st.text_input("Digite seu e-mail")
            codigo_input = st.text_input("Digite o código que você recebeu por e-mail")
            enviar_codigo = st.form_submit_button("Confirmar")

            if enviar_codigo:
                usuario = col_pessoas.find_one({"e_mail": email_input})
                if not usuario:
                    st.error("Usuário não encontrado. Entre em contato com o administrador.")
                elif usuario.get("codigo_convite") != codigo_input:
                    st.error("Código inválido. Verifique o e-mail enviado.")
                else:
                    st.success(f"Código validado! Aguarde...")
                    time.sleep(3)
                    # Guarda info na sessão
                    st.session_state.usuario_validado = True
                    st.session_state.usuario_id = usuario["_id"]
                    # Esconde formulário 1
                    container_email_codigo.empty()


    # --- FORMULÁRIO 2: Nova Senha ---
    if st.session_state.usuario_validado:
        with container_nova_senha.form("form_nova_senha", clear_on_submit=False):
            
            st.write('**Crie uma nova senha** com pelo menos 8 caracteres, contendo letras e números.')
            # st.write('Mínimo de 8 caracteres com letras e números.')
            
            nova_senha = st.text_input("Nova senha", type="password")
            confirmar_senha = st.text_input("Confirme a senha", type="password")
            salvar_senha = st.form_submit_button("Salvar")

            if salvar_senha:
                if nova_senha != confirmar_senha:
                    st.error("As senhas não coincidem.")
                elif not validar_senha(nova_senha):
                    st.error("Senha deve ter pelo menos 8 caracteres e conter letras e números.")
                else:
                    # Hash da senha
                    hash_senha = bcrypt.hashpw(nova_senha.encode("utf-8"), bcrypt.gensalt())

                    # Atualiza banco
                    col_pessoas.update_one(
                        {"_id": st.session_state.usuario_id},
                        {"$set": {"senha": hash_senha, "status": "ativo"},
                        "$unset": {"codigo_convite": ""}}
                    )

                    # Limpa sessão
                    for key in ["usuario_validado", "usuario_id"]:
                        st.session_state.pop(key, None)

                    # Mensagem final
                    sucesso = st.success(
                        "Senha cadastrada com sucesso.\n\nFaça o login normalmente."
                    )

                    time.sleep(3)
                    sucesso.empty()
                    st.rerun()



##############################################################################################################
# CAIXA DE DIÁLOGO PARA RECUPERAÇÃO DE SENHA
##############################################################################################################
@st.dialog("Recuperação de Senha")
def recuperar_senha_dialog():
    st.session_state.setdefault("codigo_enviado", False)
    st.session_state.setdefault("codigo_verificacao", "")
    st.session_state.setdefault("email_verificado", "")
    st.session_state.setdefault("codigo_validado", False)

    conteudo_dialogo = st.empty()

    # Etapa 1: Entrada do e-mail
    if not st.session_state.codigo_enviado:
        with conteudo_dialogo.form(key="recover_password_form", border=False):
            # Preenche automaticamente com email da sessão (se houver)
            email_default = st.session_state.get("email_para_recuperar", "")
            email = st.text_input("Digite seu e-mail:", value=email_default)

            if st.form_submit_button("Enviar código de verificação", icon=":material/mail:"):
                if email:
                    nome, verificar_colaboradores = encontrar_usuario_por_email(col_pessoas, email)
                   
                    if verificar_colaboradores:

                        if verificar_colaboradores.get("status", "").lower() != "ativo":
                            st.error("Usuário inativo. Entre em contato com o administrador do sistema.")
                            return
                        
                        codigo = str(random.randint(100, 999))  # Gera um código aleatório
                        with st.spinner(f"Enviando código para {email}..."):
                            if enviar_email(email, codigo):  # Envia o código por e-mail
                                st.session_state.codigo_verificacao = codigo
                                st.session_state.codigo_enviado = True
                                st.session_state.email_verificado = email
                                st.success(f"Código enviado para {email}.")
                            else:
                                st.error("Erro ao enviar o e-mail. Tente novamente.")
                    else:
                        st.error("E-mail não encontrado. Tente novamente.")
                else:
                    st.error("Por favor, insira um e-mail.")

    # --- Etapa 2: Verificação do código recebido ---
    if st.session_state.codigo_enviado and not st.session_state.codigo_validado:
        with conteudo_dialogo.form(key="codigo_verificacao_form", border=False):
            st.subheader("Código de verificação")
            email_mask = st.session_state.email_verificado.replace("@", "​@")  # Máscara leve no e-mail
            st.write(f"Um código foi enviado para: **{email_mask}**")

            codigo_input = st.text_input("Informe o código recebido por e-mail", placeholder="000")
            if st.form_submit_button("Verificar"):
                if codigo_input == st.session_state.codigo_verificacao:
                    sucesso = st.success("Código verificado com sucesso!")
                    time.sleep(2)
                    sucesso.empty()
                    st.session_state.codigo_validado = True
                else:
                    st.error("Código inválido. Tente novamente.")

    # --- Etapa 3: Definição da nova senha ---

    if st.session_state.codigo_validado:
        with conteudo_dialogo.form("nova_senha_form", border=True):
            st.markdown("### Defina sua nova senha")
            nova_senha = st.text_input("Nova senha", type="password")
            confirmar_senha = st.text_input("Confirme a senha", type="password")
            enviar_nova_senha = st.form_submit_button("Salvar")


            if enviar_nova_senha:
                if nova_senha == confirmar_senha and nova_senha.strip():
                    email = st.session_state.email_verificado

                    usuario = col_pessoas.find_one({"e_mail": email})

                    if usuario:
                        try:
                            # Gera hash seguro da senha
                            hash_senha = bcrypt.hashpw(nova_senha.encode("utf-8"), bcrypt.gensalt())

                            # Atualiza no banco o hash, não a senha em texto puro
                            result = col_pessoas.update_one(
                                {"e_mail": email},
                                {"$set": {"senha": hash_senha}}
                            )

                            if result.matched_count > 0:
                                st.success("Senha redefinida com sucesso!")

                                # Limpa variáveis de sessão
                                for key in ["codigo_enviado", "codigo_verificacao", "email_verificado", "codigo_validado"]:
                                    st.session_state.pop(key, None)

                                # Inicializa tipo de usuário
                                tipo_usuario = [x.strip() for x in usuario.get("tipo de usuário", "").split(",")]
                                st.session_state["tipo_usuario"] = tipo_usuario

                                # Marca usuário como logado e reinicia
                                st.session_state.logged_in = True
                                time.sleep(2)
                                st.rerun()
                            else:
                                st.error("Erro ao redefinir a senha. Tente novamente.")
                        except Exception as e:
                            st.error(f"Erro ao atualizar a senha: {e}")
                    else:
                        st.error("Nenhum usuário encontrado com esse e-mail.")
                else:
                    st.error("As senhas não coincidem ou estão vazias.")






##############################################################################################################
# TELA DE LOGIN
##############################################################################################################


def login():

    # ##############################################################################################################
    # CONFIGURAÇÕES DE ESTILO DA TELA DE LOGIN
    # ##############################################################################################################

    # Carrega a imagem de fundo
    with open("images/img_login_veredas_selecao_tratada.png", "rb") as arquivo:
        imagem_base64 = base64.b64encode(arquivo.read()).decode("utf-8")

    # Identificador e CSS exclusivos da tela de login
    st.markdown(f"""
    <div id="login-page-marker"></div>

    <style>

    /* Esconde o cabeçalho */
    .stApp:has(#login-page-marker) header {{
        visibility: hidden;
    }}

    /* Imagem de fundo */
    .stApp:has(#login-page-marker) {{
        background-image:
            linear-gradient(rgba(0,0,0,.15), rgba(0,0,0,.15)),
            url("data:image/jpeg;base64,{imagem_base64}");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }}

    /* Remove espaçamentos */
    .stApp:has(#login-page-marker) .block-container {{
        padding-top: 15vh;
        padding-bottom: 0;
        padding-left: 0;
        padding-right: 0;
        max-width: 100%;
    }}

    /* Card de login */
    .stApp:has(#login-page-marker) div[data-testid="stHorizontalBlock"] > div:nth-child(2) > div[data-testid="stVerticalBlock"] {{
        background: white;
        padding: 35px;
        border-radius: 20px;
        box-shadow: 0 15px 40px rgba(0,0,0,.30);
    }}

    /* Rodapé */
    .stApp:has(#login-page-marker) .rodape {{
        text-align: center;
        color: #999;
        margin-top: 30px;
        font-size: 13px;
    }}

    </style>
    """, unsafe_allow_html=True)




    # ##############################################################################################################
    # FORMULÁRIO DE LOGIN
    # ##############################################################################################################





    with st.container(horizontal=True, horizontal_alignment="center"):

        with container_cinza(width=350):

            # Logo centralizada
            with st.container(horizontal=True, horizontal_alignment="center"):
                st.image("images/logo_selecao.png", width=270)

            st.write("")

            # Formulário de autenticação
            with st.form("login_form", border=False):

                # Campo de e-mail
                email_input = st.text_input(
                    "E-mail",
                    width="stretch"
                )

                # Campo de senha
                password = st.text_input(
                    "Senha",
                    type="password",
                    width="stretch"
                )

                st.write('')

                # Autenticação
                if st.form_submit_button("Entrar", type="primary", width="stretch"):

                    # Busca pelo e-mail
                    usuario_encontrado = col_pessoas.find_one({
                        "e_mail": {
                            "$regex": f"^{email_input.strip()}$",
                            "$options": "i"
                        }
                    })

                    # Salva o e-mail para possível recuperação de senha
                    st.session_state["email_para_recuperar"] = email_input.strip()

                    if usuario_encontrado:

                        senha_hash = usuario_encontrado.get("senha")

                        # Verifica a senha
                        if (
                            isinstance(senha_hash, bytes)
                            and bcrypt.checkpw(
                                password.encode("utf-8"),
                                senha_hash
                            )
                        ):

                            # Verifica o status do usuário
                            if usuario_encontrado.get("status", "").lower() != "ativo":

                                st.error(
                                    "Usuário inativo. Entre em contato com a equipe do CEPF."
                                )

                                st.stop()

                            # Recupera o tipo de usuário
                            tipo_usuario = usuario_encontrado.get("tipo_usuario", "")

                            # Registra a autenticação
                            st.session_state["logged_in"] = True
                            st.session_state["tipo_usuario"] = tipo_usuario
                            st.session_state["nome"] = usuario_encontrado.get("nome_completo")
                            st.session_state["id_usuario"] = usuario_encontrado.get("_id")
                            st.session_state["projetos"] = usuario_encontrado.get("projetos", [])

                            # Reinicia a aplicação
                            st.rerun()

                        else:
                            st.error("E-mail ou senha inválidos!")

                    else:
                        st.error("E-mail ou senha inválidos!")

            # Espaçamento
            st.write("")

            # Botões auxiliares
            with st.container(horizontal=True, horizontal_alignment="center", gap="small"):

                # Recuperação de senha
                st.button(
                    "Esqueci a senha",
                    key="forgot_password",
                    type="tertiary",
                    on_click=recuperar_senha_dialog
                )

                # Primeiro acesso
                st.button(
                    "Primeiro acesso",
                    key="primeiro_acesso",
                    type="tertiary",
                    on_click=primeiro_acesso_dialog
                )





##############################################################################################################
# EXECUÇÃO PRINCIPAL
##############################################################################################################

# Verifica autenticação
if "logged_in" not in st.session_state or not st.session_state["logged_in"]:

    login()

else:


    # Define as páginas disponíveis para cada tipo de usuário (com seções)

    pags_por_tipo = {

        "home_admin": {

            "Editais": [
                st.Page(
                    "editais_lista.py",
                    title="Editais",
                    icon=":material/campaign:"
                ),
                st.Page(
                    "editais_novo.py",
                    title="Novo edital",
                    icon=":material/add_circle:"
                ),
            ],

            "Pessoas": [
                st.Page(
                    "pessoas_equipe.py",
                    title="Equipe",
                    icon=":material/badge:"
                ),
                st.Page(
                    "pessoas_avaliadores.py",
                    title="Avaliadores",
                    icon=":material/group:"
                ),
                st.Page(
                    "pessoas_visitantes.py",
                    title="Visitantes",
                    icon=":material/visibility:"
                ),
                st.Page(
                    "pessoas_cadastrar.py",
                    title="Convidar pessoas",
                    icon=":material/person_add:"
                ),
                st.Page(
                    "pessoas_convites.py",
                    title="Convites pendentes",
                    icon=":material/mail:"
                ),
            ],

            "Sessão": [
                st.Page(
                    "sair.py",
                    title="Sair",
                    icon=":material/logout:"
                ),
            ],
        },

        "home_equipe": {

            "Editais": [
                st.Page(
                    "editais_lista.py",
                    title="Editais",
                    icon=":material/campaign:"
                ),
                st.Page(
                    "editais_novo.py",
                    title="Novo edital",
                    icon=":material/add_circle:"
                ),
            ],
            "Pessoas": [
                st.Page(
                    "pessoas_equipe.py",
                    title="Equipe",
                    icon=":material/badge:"
                ),
                st.Page(
                    "pessoas_avaliadores.py",
                    title="Avaliadores",
                    icon=":material/group:"
                ),
                st.Page(
                    "pessoas_visitantes.py",
                    title="Visitantes",
                    icon=":material/visibility:"
                ),
                st.Page(
                    "pessoas_cadastrar.py",
                    title="Convidar pessoas",
                    icon=":material/person_add:"
                ),
                st.Page(
                    "pessoas_convites.py",
                    title="Convites pendentes",
                    icon=":material/mail:"
                ),
            ],

            "Sessão": [
                st.Page(
                    "sair.py",
                    title="Sair",
                    icon=":material/logout:"
                ),
            ],
        },

        "home_avaliador": {

            "Editais": [
                st.Page(
                    "editais_lista.py",
                    title="Editais",
                    icon=":material/analytics:"
                ),

            ],

            "Sessão": [
                st.Page(
                    "sair.py",
                    title="Sair",
                    icon=":material/logout:"
                ),
            ],
        },



        # Páginas disponíveis durante a consulta de um edital.
        "ver_projetos": {

            # Menu do avaliador
            "Edital": (
                [
                    st.Page(
                        "edital_projetos.py",
                        title="Projetos",
                        icon=":material/folder_open:"
                    ),
                    st.Page(
                        "edital_estatisticas.py",
                        title="Estatísticas",
                        icon=":material/analytics:"
                    ),
                ]
                if st.session_state.get("tipo_usuario") == "avaliador"
                
                
                # Menu dos demais usuários
                
                else [
                    st.Page(
                        "edital_projetos.py",
                        title="Projetos",
                        icon=":material/folder_open:"
                    ),
                    st.Page(
                        "edital_estagios.py",
                        title="Estágios",
                        icon=":material/format_list_numbered:"
                    ),
                    st.Page(
                        "edital_resultado.py",
                        title="Resultado",
                        icon=":material/emoji_events:"
                    ),
                    st.Page(
                        "edital_tags.py",
                        title="Tags",
                        icon=":material/sell:"
                    ),
                    st.Page(
                        "edital_gerenciar.py",
                        title="Gerenciar",
                        icon=":material/settings:"
                    ),
                    st.Page(
                        "edital_estatisticas.py",
                        title="Estatísticas",
                        icon=":material/analytics:"
                    ),
                ]
            ),

            "Navegação": [
                st.Page(
                    voltar_para_home,
                    title="Voltar para Home",
                    icon=":material/home:"
                ),
                st.Page(
                    "sair.py",
                    title="Sair",
                    icon=":material/logout:"
                ),
            ],
        },





        # Páginas disponíveis durante a consulta de um projeto individual.
        "ver_projeto": {

            "Projeto": [
                st.Page(
                    "projeto_visao_geral.py",
                    title="Projeto",
                    icon=":material/description:"
                ),
                st.Page(
                    "projeto_anotacoes.py",
                    title="Anotações",
                    icon=":material/edit_note:"
                ),
                st.Page(
                    "projeto_mensagens.py",
                    title="Mensagens",
                    icon=":material/mail:"
                ),
            ],

            "Navegação": [
                st.Page(
                    voltar_para_edital,
                    title="Voltar para o Edital",
                    icon=":material/campaign:"
                ),
                st.Page(
                    voltar_para_home,
                    title="Voltar para Home",
                    icon=":material/home:"
                ),
                st.Page(
                    "sair.py",
                    title="Sair",
                    icon=":material/logout:"
                ),

            ],

        },

    }


    # Inicializa variáveis de controle no session_state ----------------------
    # Inicializa a página atual se não existir
    if "pagina_atual" not in st.session_state:
        st.session_state.pagina_atual = None

    # Inicializa a projeto atual se não existir
    if "projeto_atual" not in st.session_state:
        st.session_state.projeto_atual = None
    # ----------------------------------------------------------------------




    # Garante que tipo_usuario existe
    # tipo_usuario = set(st.session_state.get("tipo_usuario", []))
    tipo_usuario = st.session_state.get("tipo_usuario", "")


    # ROTEAMENTO DO ADMIN --------------------------------------------------
    if tipo_usuario == "admin":

        if st.session_state.pagina_atual is None:
            st.session_state.pagina_atual = "home_admin"

        if st.session_state.pagina_atual == "home_admin":
            pages = pags_por_tipo["home_admin"]

        elif st.session_state.pagina_atual == "ver_projetos":
            pages = pags_por_tipo["ver_projetos"]

        elif st.session_state.pagina_atual == "ver_projeto":
            pages = pags_por_tipo["ver_projeto"]


    # ROTEAMENTO DA EQUIPE
    elif tipo_usuario == "equipe":

        if st.session_state.pagina_atual is None:
            st.session_state.pagina_atual = "home_equipe"

        if st.session_state.pagina_atual == "home_equipe":
            pages = pags_por_tipo["home_equipe"]

        elif st.session_state.pagina_atual == "ver_projetos":
            pages = pags_por_tipo["ver_projetos"]

        elif st.session_state.pagina_atual == "ver_projeto":
            pages = pags_por_tipo["ver_projeto"]


    # ROTEAMENTO DO AVALIADOR
    elif tipo_usuario == "avaliador":

        if st.session_state.pagina_atual is None:
            st.session_state.pagina_atual = "home_avaliador"

        if st.session_state.pagina_atual == "home_avaliador":
            pages = pags_por_tipo["home_avaliador"]

        elif st.session_state.pagina_atual == "ver_projetos":
            pages = pags_por_tipo["ver_projetos"]

        elif st.session_state.pagina_atual == "ver_projeto":
            pages = pags_por_tipo["ver_projeto"]




    # Cria e executa a navegação
    pg = st.navigation(pages)
    pg.run()

