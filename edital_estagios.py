import streamlit as st
import pandas as pd
import time
import uuid

from streamlit_sortables import sort_items
from funcoes_auxiliares import (
    conectar_mongo_ieb_selecao,
    renderizar_perguntas_estagios_sidebar
    )


###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
###########################################################################################################

db = conectar_mongo_ieb_selecao()
colecao_editais = db.editais


###########################################################################################################
# IDENTIFICAÇÃO DO EDITAL
###########################################################################################################

st.logo("images/logo_selecao.png", size="large")

tipo_usuario = st.session_state["tipo_usuario"]

# Recupera o edital selecionado na navegação.
edital_selecionado = st.session_state.get("edital_selecionado")

if not edital_selecionado:
    st.error("Nenhum edital foi selecionado.")
    st.stop()

# Recupera os dados atualizados do edital no MongoDB.
edital = colecao_editais.find_one(
    {"_id": edital_selecionado["_id"]}
)

if not edital:
    st.error("O edital selecionado não foi encontrado no banco de dados.")
    st.stop()

codigo_edital = edital["codigo_edital"]
id_edital = str(edital["_id"])


estagios = sorted(
    edital.get("estagios", []),
    key=lambda x: x.get("ordem_estagio", 999)
)




###########################################################################################################
# FUNÇÕES
###########################################################################################################



# DIALOG PARA CADASTRAR NOVA PERGUNTA

@st.dialog("Nova pergunta", width="medium")
def dialog_nova_pergunta(estagio, perguntas):

    base_key = f"{codigo_edital}_{estagio['id']}_nova"

    texto = st.text_input(
        "Texto da pergunta",
        key=f"{base_key}_texto"
    )

    # Tipos de pergunta disponíveis para cadastro.
    mapa_tipos = {
        "texto_curto": "Resposta curta",
        "texto_longo": "Resposta longa",
        "numero": "Número / Nota",
        "multipla_escolha": "Múltipla escolha",
        "escolha_unica": "Escolha única",
        "titulo": "Título",
        "subtitulo": "Subtítulo",
        "paragrafo": "Parágrafo"
    }

    tipo = st.selectbox(
        "Tipo",
        options=list(mapa_tipos.keys()),
        format_func=lambda valor: mapa_tipos[valor],
        key=f"{base_key}_tipo",
        width=300
    )

    # Configuração da faixa de notas.
    nota_minima = None
    nota_maxima = None

    if tipo == "numero":

        with st.container(horizontal=True):

            nota_minima = st.number_input(
                "Nota mínima",
                value=0,
                step=1,
                key=f"{base_key}_nota_minima",
                width=200
            )

            nota_maxima = st.number_input(
                "Nota máxima",
                value=10,
                step=1,
                key=f"{base_key}_nota_maxima",
                width=200
            )

    opcoes = []

    if tipo in ["multipla_escolha", "escolha_unica"]:

        opcoes = st.text_area(
            "Opções (uma por linha)",
            key=f"{base_key}_opcoes"
        ).split("\n")

    if st.button(
        "Salvar pergunta",
        type="primary",
        icon=":material/save:",
        key=f"{base_key}_salvar"
    ):

        if not texto.strip():
            st.error("O texto é obrigatório.")

        elif tipo == "numero" and nota_maxima < nota_minima:
            st.error("A nota máxima não pode ser menor que a nota mínima.")

        elif tipo in ["multipla_escolha", "escolha_unica"] and not any(o.strip() for o in opcoes):
            st.error("Informe pelo menos uma opção.")

        else:

            nova = {
                "id": uuid.uuid4().hex,
                "ordem": len(perguntas) + 1,
                "tipo": tipo,
                "pergunta": texto.strip()
            }

            if tipo == "numero":
                nova["nota_minima"] = int(nota_minima)
                nova["nota_maxima"] = int(nota_maxima)

            if tipo in ["multipla_escolha", "escolha_unica"]:
                nova["opcoes"] = [
                    o.strip() for o in opcoes if o.strip()
                ]

            colecao_editais.update_one(
                {"_id": edital["_id"]},
                {
                    "$push": {
                        "estagios.$[e].perguntas_estagio": nova
                    }
                },
                array_filters=[
                    {"e.id": estagio["id"]}
                ]
            )

            st.toast(
                "Pergunta criada com sucesso.",
                icon=":material/check:"
            )

            time.sleep(3)
            st.rerun()





# DIALOG PARA EDITAR PERGUNTA

@st.dialog("Editar pergunta")
def dialog_editar_pergunta(estagio, pergunta_atual, perguntas):

    base_key = f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_editar"

    # Tipos de pergunta disponíveis para edição.
    mapa_tipos = {
        "texto_curto": "Resposta curta",
        "texto_longo": "Resposta longa",
        "numero": "Número / Nota",
        "multipla_escolha": "Múltipla escolha",
        "escolha_unica": "Escolha única",
        "titulo": "Título",
        "subtitulo": "Subtítulo",
        "paragrafo": "Parágrafo"
    }

    tipo = st.selectbox(
        "Tipo",
        options=list(mapa_tipos.keys()),
        format_func=lambda valor: mapa_tipos[valor],
        index=list(mapa_tipos.keys()).index(pergunta_atual["tipo"]),
        key=f"{base_key}_tipo",
        width=300
    )

    # Campo de texto conforme o tipo de pergunta.
    if tipo == "paragrafo":

        texto = st.text_area(
            "Texto da pergunta",
            value=pergunta_atual.get("pergunta", ""),
            key=f"{base_key}_texto"
        )

    else:

        texto = st.text_input(
            "Texto da pergunta",
            value=pergunta_atual.get("pergunta", ""),
            key=f"{base_key}_texto"
        )

    # Configuração da faixa de notas.
    nota_minima = None
    nota_maxima = None

    if tipo == "numero":

        with st.container(horizontal=True):

            nota_minima = st.number_input(
                "Nota mínima",
                value=pergunta_atual.get("nota_minima", 0),
                step=1,
                key=f"{base_key}_nota_minima",
                width=200
            )

            nota_maxima = st.number_input(
                "Nota máxima",
                value=pergunta_atual.get("nota_maxima", 10),
                step=1,
                key=f"{base_key}_nota_maxima",
                width=200
            )

    # Recupera as opções existentes.
    if tipo in ["multipla_escolha", "escolha_unica"]:

        opcoes = st.text_area(
            "Opções (uma por linha)",
            value="\n".join(pergunta_atual.get("opcoes", [])),
            key=f"{base_key}_opcoes"
        ).split("\n")

    else:
        opcoes = []

    st.write("")

    ###################################################################################################
    # BOTÕES DE SALVAR E EXCLUIR
    ###################################################################################################

    with st.container(
        horizontal=True,
        horizontal_alignment="distribute"
    ):

        if st.button(
            "Salvar alterações",
            type="primary",
            icon=":material/save:",
            key=f"{base_key}_salvar"
        ):

            if not texto.strip():

                st.error("O texto não pode ficar vazio.")

            elif tipo == "numero" and nota_maxima < nota_minima:

                st.error("A nota máxima não pode ser menor que a nota mínima.")

            elif tipo in ["multipla_escolha", "escolha_unica"] and not any(o.strip() for o in opcoes):

                st.error("Informe pelo menos uma opção.")

            else:

                nova = {
                    "id": pergunta_atual["id"],
                    "tipo": tipo,
                    "ordem": pergunta_atual["ordem"],
                    "pergunta": texto.strip()
                }

                if tipo == "numero":
                    nova["nota_minima"] = int(nota_minima)
                    nova["nota_maxima"] = int(nota_maxima)

                if tipo in ["multipla_escolha", "escolha_unica"]:
                    nova["opcoes"] = [
                        o.strip() for o in opcoes if o.strip()
                    ]

                perguntas_atualizadas = [
                    nova if p.get("id") == pergunta_atual["id"] else p
                    for p in perguntas
                ]

                colecao_editais.update_one(
                    {"_id": edital["_id"]},
                    {
                        "$set": {
                            "estagios.$[e].perguntas_estagio": perguntas_atualizadas
                        }
                    },
                    array_filters=[
                        {"e.id": estagio["id"]}
                    ]
                )

                st.toast(
                    "Pergunta atualizada com sucesso.",
                    icon=":material/check:"
                )

                time.sleep(3)
                st.rerun()

        if st.button(
            "",
            type="secondary",
            icon=":material/delete:",
            help="Excluir pergunta",
            key=f"{base_key}_excluir"
        ):
            st.session_state[f"{base_key}_confirmar_exclusao"] = True

    ###################################################################################################
    # VERIFICAÇÃO E CONFIRMAÇÃO DA EXCLUSÃO
    ###################################################################################################

    key_confirmacao = f"{base_key}_confirmar_exclusao"

    if st.session_state.get(key_confirmacao, False):

        # Recupera projetos do mesmo edital.
        projetos_edital = db.projetos.find(
            {"id_edital": id_edital},
            {
                "codigo_recebimento": 1,
                "nome_organizacao": 1,
                "respostas_estagios": 1
            }
        )

        projetos_com_resposta = []

        for projeto in projetos_edital:

            # Verifica respostas vinculadas à pergunta e ao estágio.
            respostas_estagio = [
                r for r in projeto.get("respostas_estagios", [])
                if r.get("id_estagio") == estagio["id"]
            ]

            possui_resposta = any(
                resposta.get("resposta") not in [None, ""]
                for registro in respostas_estagio
                for resposta in registro.get("respostas", [])
                if resposta.get("id_pergunta") == pergunta_atual["id"]
            )

            if possui_resposta:

                identificacao = projeto.get(
                    "codigo_recebimento",
                    str(projeto["_id"])
                )

                nome_organizacao = projeto.get("nome_organizacao", "")

                projetos_com_resposta.append(
                    f"- **{identificacao}**"
                    + (f" — {nome_organizacao}" if nome_organizacao else "")
                )

        st.divider()

        if projetos_com_resposta:

            st.warning(
                "Não será possível excluir esta pergunta, pois existem "
                "respostas registradas nos seguintes projetos:\n\n"
                + "\n".join(projetos_com_resposta),
                icon=":material/block:"
            )

            if st.button(
                "Fechar",
                type="secondary",
                key=f"{base_key}_fechar_bloqueio"
            ):
                st.session_state[key_confirmacao] = False
                st.rerun()

        else:

            st.warning(
                "Deseja realmente excluiresta pergunta? Esta operação não poderá ser desfeita.",
                icon=":material/warning:"
            )

            with st.container(horizontal=True):

                if st.button(
                    "Confirmar exclusão",
                    type="primary",
                    icon=":material/delete:",
                    key=f"{base_key}_confirmar"
                ):

                    # Remove somente a pergunta selecionada.
                    colecao_editais.update_one(
                        {"_id": edital["_id"]},
                        {
                            "$pull": {
                                "estagios.$[e].perguntas_estagio": {
                                    "id": pergunta_atual["id"]
                                }
                            }
                        },
                        array_filters=[
                            {"e.id": estagio["id"]}
                        ]
                    )

                    st.session_state[key_confirmacao] = False

                    st.toast(
                        "Pergunta excluída com sucesso.",
                        icon=":material/check:"
                    )

                    time.sleep(3)
                    st.rerun()

                if st.button(
                    "Cancelar",
                    type="secondary",
                    key=f"{base_key}_cancelar"
                ):

                    st.session_state[key_confirmacao] = False
                    st.rerun()








###########################################################################################################
# INÍCIO DA INTERFACE
###########################################################################################################



st.header("Estágios")


###########################################################################################################
# POPOVER PARA CRIAR NOVO ESTÁGIO
###########################################################################################################

with st.container(horizontal=True, horizontal_alignment="right"):
    

    with st.popover("Novo estágio", icon=":material/add:"):

        nome_estagio = st.text_input("Nome do estágio")

        ordem_estagio = st.number_input(
            "Ordem do estágio",
            min_value=1,
            value=len(estagios) + 1,
            step=1
        )

        if st.button(
            "Criar estágio",
            type="primary",
            icon=":material/save:"
        ):

            if not nome_estagio.strip():
                st.error("O nome do estágio é obrigatório.")

            elif ordem_estagio in [e["ordem_estagio"] for e in estagios]:
                st.error("Já existe um estágio com essa ordem.")

            else:

                colecao_editais.update_one(
                    {"_id": edital["_id"]},
                    {
                        "$push": {
                            "estagios": {
                                "id": uuid.uuid4().hex,
                                "nome_estagio": nome_estagio.strip(),
                                "ordem_estagio": ordem_estagio,
                                "perguntas_estagio": []
                            }
                        }
                    }
                )

                st.toast(
                    "Estágio criado com sucesso.",
                    icon=":material/check:"
                )

                time.sleep(3)
                st.rerun()

st.write("")


###########################################################################################################
# LISTAGEM DOS ESTÁGIOS 
###########################################################################################################


if not estagios:
    st.caption("Nenhum estágio cadastrado.")
else:
    for estagio in estagios:

        perguntas = sorted(
            estagio.get("perguntas_estagio", []),
            key=lambda x: x.get("ordem", 9999)
        )

        titulo_expander = (
            f"{str(estagio['ordem_estagio'])} - "
            f"{estagio['nome_estagio']} "
            f"({str(len(perguntas))} perguntas)"
        )

        with st.expander(titulo_expander, expanded=False):

            ###################################################################################################
            # SEGMENTED CONTROL DE AÇÕES 
            ###################################################################################################

            key_acao = f"acao_{codigo_edital}_{estagio['id']}"

            if key_acao not in st.session_state:
                st.session_state[key_acao] = "Ver perguntas"



            acao = st.segmented_control(
                "",
                [
                    "Editar estágio",
                    "Perguntas",
                    "Selecionar avaliadores",
                    "Distribuir projetos"
                ],
                width="stretch",
                key=f"acao_{codigo_edital}_{estagio['id']}"
            )







            ###################################################################################################
            #  PERGUNTAS
            ###################################################################################################



            if acao == "Perguntas":


                # Controle dos botões de ações das perguntas.

                key_reordenar = f"reordenar_{codigo_edital}_{estagio['id']}"

                if key_reordenar not in st.session_state:
                    st.session_state[key_reordenar] = False


                st.write('')

                with st.container(horizontal=True):

                    if not st.session_state[key_reordenar]:

                        # Botão para abrir o diálogo de nova pergunta.
                        if st.button(
                            "Nova pergunta",
                            icon=":material/add:",
                            type="secondary",
                            key=f"{codigo_edital}_{estagio['id']}_abrir_nova_pergunta"
                        ):
                            dialog_nova_pergunta(estagio, perguntas)

                    # Botão para alternar entre os modos de listagem e reordenação.
                    if st.button(
                        "Voltar" if st.session_state[key_reordenar] else "Reordenar",
                        icon=":material/arrow_back:" if st.session_state[key_reordenar] else ":material/swap_vert:",
                        type="secondary",
                        key=f"{key_reordenar}_botao"
                    ):
                        st.session_state[key_reordenar] = not st.session_state[key_reordenar]
                        st.rerun()



                    with st.popover(
                        "Copiar de outro estágio",
                        icon=":material/content_copy:"
                    ):

                        # Recupera os editais disponíveis.
                        editais_disponiveis = list(
                            colecao_editais.find(
                                {},
                                {
                                    "codigo_edital": 1,
                                    "nome_edital": 1,
                                    "estagios": 1
                                }
                            )
                        )

                        mapa_editais = {
                            str(e["_id"]): f"{e['codigo_edital']} - {e['nome_edital']}"
                            for e in editais_disponiveis
                        }

                        # Identificação do edital de origem.
                        ids_editais = list(mapa_editais.keys())

                        id_edital_origem = st.selectbox(
                            "Edital",
                            options=ids_editais,
                            format_func=lambda x: mapa_editais[x],
                            key=f"copiar_edital_{codigo_edital}_{estagio['id']}"
                        )

                        # Recupera os estágios do edital selecionado.
                        edital_origem = next(
                            e for e in editais_disponiveis
                            if str(e["_id"]) == id_edital_origem
                        )

                        estagios_origem = sorted(
                            [
                                e for e in edital_origem.get("estagios", [])
                                if not (
                                    str(edital_origem["_id"]) == id_edital
                                    and e["id"] == estagio["id"]
                                )
                            ],
                            key=lambda x: x.get("ordem_estagio", 999)
                        )

                        mapa_estagios = {
                            e["id"]: e["nome_estagio"]
                            for e in estagios_origem
                        }

                        if not mapa_estagios:

                            st.caption("Nenhum outro estágio disponível neste edital.")

                        else:

                            id_estagio_origem = st.selectbox(
                                "Estágio",
                                options=list(mapa_estagios.keys()),
                                format_func=lambda x: mapa_estagios[x],
                                key=f"copiar_estagio_{codigo_edital}_{estagio['id']}"
                            )

                            if st.button(
                                "Copiar perguntas",
                                type="primary",
                                icon=":material/content_copy:",
                                key=f"executar_copia_{codigo_edital}_{estagio['id']}"
                            ):

                                # Recupera as perguntas do estágio de origem.
                                estagio_origem = next(
                                    e for e in estagios_origem
                                    if e["id"] == id_estagio_origem
                                )

                                perguntas_origem = sorted(
                                    estagio_origem.get("perguntas_estagio", []),
                                    key=lambda x: x.get("ordem", 9999)
                                )

                                if not perguntas_origem:

                                    st.error("O estágio selecionado não possui perguntas.")

                                else:

                                    # Define a próxima posição disponível.
                                    proxima_ordem = max(
                                        [p.get("ordem", 0) for p in perguntas],
                                        default=0
                                    ) + 1

                                    perguntas_copiadas = []

                                    for indice, pergunta in enumerate(perguntas_origem):

                                        nova_pergunta = {
                                            **pergunta,
                                            "id": uuid.uuid4().hex,
                                            "ordem": proxima_ordem + indice
                                        }

                                        perguntas_copiadas.append(nova_pergunta)

                                    # Acrescenta as perguntas sem substituir as existentes.
                                    colecao_editais.update_one(
                                        {"_id": edital["_id"]},
                                        {
                                            "$push": {
                                                "estagios.$[e].perguntas_estagio": {
                                                    "$each": perguntas_copiadas
                                                }
                                            }
                                        },
                                        array_filters=[
                                            {"e.id": estagio["id"]}
                                        ]
                                    )

                                    st.toast(
                                        f"{len(perguntas_copiadas)} pergunta(s) copiada(s) com sucesso.",
                                        icon=":material/check:"
                                    )

                                    time.sleep(3)
                                    st.rerun()




                ###################################################################################################
                # LISTAGEM DAS PERGUNTAS
                ###################################################################################################

                # MODO DE REORDENAÇÃO

                if st.session_state[key_reordenar]:

                    if not perguntas:

                        st.caption("Nenhuma pergunta para reordenar.")

                    else:

                        mapa_reordenacao = {
                            f"{p['ordem']}. {p['pergunta']}" + ("\u200b" * indice): p["id"]
                            for indice, p in enumerate(perguntas)
                        }

                        nova_ordem = sort_items(
                            items=list(mapa_reordenacao.keys()),
                            direction="vertical"
                        )

                        if st.button(
                            "Salvar nova ordem",
                            type="primary",
                            icon=":material/save:",
                            key=f"{codigo_edital}_{estagio['id']}_salvar_reordenacao"
                        ):

                            novas = []

                            for i, item in enumerate(nova_ordem, start=1):

                                id_pergunta = mapa_reordenacao[item]

                                pergunta = next(
                                    p for p in perguntas
                                    if p["id"] == id_pergunta
                                )

                                # Atualiza somente a posição da pergunta.
                                pergunta_atualizada = {
                                    **pergunta,
                                    "ordem": i
                                }

                                novas.append(pergunta_atualizada)

                            colecao_editais.update_one(
                                {"_id": edital["_id"]},
                                {
                                    "$set": {
                                        "estagios.$[e].perguntas_estagio": novas
                                    }
                                },
                                array_filters=[
                                    {"e.id": estagio["id"]}
                                ]
                            )

                            st.toast(
                                "Ordem atualizada com sucesso.",
                                icon=":material/check:"
                            )

                            time.sleep(3)
                            st.rerun()

                # MODO DE LISTAGEM

                else:


                    st.write("")



                    if not perguntas:

                        st.caption("Nenhuma pergunta cadastrada.")

                    else:



                        for p in perguntas:

                            tipo_legivel = {
                                "texto_curto": "resposta curta",
                                "texto_longo": "resposta longa",
                                "numero": "número",
                                "multipla_escolha": "múltipla escolha",
                                "escolha_unica": "escolha única",
                                "titulo": "título",
                                "subtitulo": "subtítulo",
                                "paragrafo": "parágrafo"
                            }.get(p["tipo"], p["tipo"])

                            with st.container(horizontal=True, vertical_alignment="center"):

                                # Renderização conforme o tipo de pergunta.
                                if p["tipo"] == "titulo":

                                    st.markdown(
                                        f"### {p['pergunta']} *( {tipo_legivel} )*"
                                    )

                                elif p["tipo"] == "subtitulo":

                                    st.markdown(
                                        f"#### {p['pergunta']} *( {tipo_legivel} )*"
                                    )

                                else:

                                    st.write(
                                        f"{str(p['ordem'])}. **{p['pergunta']}** "
                                        f"*( {tipo_legivel} )*"
                                    )

                                if st.button(
                                    "",
                                    key=f"editar_pergunta_{codigo_edital}_{estagio['id']}_{p['id']}",
                                    icon=":material/edit:",
                                    type="tertiary",
                                    
                                ):

                                    dialog_editar_pergunta(estagio, p, perguntas)





            ###################################################################################################
            # EDITAR ESTÁGIO
            ###################################################################################################

            elif acao == "Editar estágio":
                base_key = f"{codigo_edital}_{estagio['id']}_estagio"
                

                novo_nome = st.text_input(
                    "Nome do estágio",
                    value=estagio["nome_estagio"],
                    key=f"{base_key}_nome"
                )

                nova_ordem = st.number_input(
                    "Ordem do estágio",
                    min_value=1,
                    value=estagio["ordem_estagio"],
                    step=1,
                    key=f"{base_key}_ordem"
                )

                if st.button(
                    "Salvar estágio",
                    type="primary",
                    icon=":material/save:",
                    key=f"{base_key}_salvar"
                ):
                    ordens_existentes = [
                        e["ordem_estagio"] for e in estagios
                        if e["ordem_estagio"] != estagio["ordem_estagio"]
                    ]

                    if nova_ordem in ordens_existentes:
                        st.error("Já existe um estágio com essa ordem.")
                    elif not novo_nome.strip():
                        st.error("O nome do estágio é obrigatório.")
                    else:
                        colecao_editais.update_one(
                            {"_id": edital["_id"]},
                            {"$set": {
                                "estagios.$[e].nome_estagio": novo_nome.strip(),
                                "estagios.$[e].ordem_estagio": nova_ordem
                            }},
                            array_filters=[
                                {"e.id": estagio["id"]}
                            ]
                        )

                        st.success(
                            "Estágio atualizado com sucesso.",
                            icon=":material/check:"
                        )
                        time.sleep(3)
                        st.rerun()

            ###################################################################################################
            # NOVA PERGUNTA
            ###################################################################################################

            elif acao == "Nova pergunta":

                base_key = f"{codigo_edital}_{estagio['id']}_nova"

                texto = st.text_input(
                    "Texto da pergunta",
                    key=f"{base_key}_texto"
                )

                # Tipos de pergunta e respectivas descrições para exibição.
                mapa_tipos = {
                    "texto_curto": "Resposta curta",
                    "texto_longo": "Resposta longa",
                    "numero": "Número / Nota",
                    "multipla_escolha": "Múltipla escolha",
                    "escolha_unica": "Escolha única",
                    "titulo": "Título",
                    "subtitulo": "Subtítulo",
                    "paragrafo": "Parágrafo"
                }

                tipo = st.selectbox(
                    "Tipo",
                    options=list(mapa_tipos.keys()),
                    format_func=lambda valor: mapa_tipos[valor],
                    key=f"{base_key}_tipo",
                    width=300
                )

                # Configuração da faixa de notas.
                nota_minima = None
                nota_maxima = None

                with st.container(horizontal=True):

                    if tipo == "numero":

                            nota_minima = st.number_input(
                                "Nota mínima",
                                value=0,
                                step=1,
                                key=f"{base_key}_nota_minima",
                                width=200
                            )

                            nota_maxima = st.number_input(
                                "Nota máxima",
                                value=10,
                                step=1,
                                key=f"{base_key}_nota_maxima",
                                width=200
                            )

                opcoes = []

                if tipo in ["multipla_escolha", "escolha_unica"]:
                    opcoes = st.text_area(
                        "Opções (uma por linha)",
                        key=f"{base_key}_opcoes"
                    ).split("\n")

                if st.button(
                    "Salvar pergunta",
                    type="primary",
                    icon=":material/save:",
                    key=f"{base_key}_salvar"
                ):
                    if not texto.strip():
                        st.error("O texto é obrigatório.")

                    elif tipo == "numero" and nota_maxima < nota_minima:
                        st.error("A nota máxima não pode ser menor que a nota mínima.")

                    elif tipo in ["multipla_escolha", "escolha_unica"] and not any(o.strip() for o in opcoes):
                        st.error("Informe pelo menos uma opção.")

                    else:
                        nova = {
                            "id": uuid.uuid4().hex,
                            "ordem": len(perguntas) + 1,
                            "tipo": tipo,
                            "pergunta": texto.strip()
                        }

                        # Armazena os limites da escala quando a pergunta for numérica.
                        if tipo == "numero":
                            nova["nota_minima"] = int(nota_minima)
                            nova["nota_maxima"] = int(nota_maxima)


                        if tipo in ["multipla_escolha", "escolha_unica"]:
                            nova["opcoes"] = [o.strip() for o in opcoes if o.strip()]

                        colecao_editais.update_one(
                            {"_id": edital["_id"]},
                            {"$push": {
                                "estagios.$[e].perguntas_estagio": nova
                            }},
                            array_filters=[
                                {"e.id": estagio["id"]}
                            ]
                        )

                        st.success(
                            "Pergunta criada com sucesso.",
                            icon=":material/check:"
                        )
                        time.sleep(3)
                        st.rerun()


            ###################################################################################################
            # EDITAR PERGUNTA
            ###################################################################################################

            elif acao == "Editar pergunta":

                if not perguntas:
                    st.caption("Nenhuma pergunta cadastrada.")
                else:

                    # Mapa de identificação das perguntas pelo ID
                    mapa_perguntas = {
                        p["id"]: f"{str(p['ordem'])}. {p['pergunta']}"
                        for p in perguntas
                    }

                    id_pergunta_selecionada = st.selectbox(
                        "Selecione a pergunta",
                        options=list(mapa_perguntas.keys()),
                        format_func=lambda pergunta_id: mapa_perguntas[pergunta_id],
                        key=f"{codigo_edital}_{estagio['id']}_pergunta_editar"
                    )

                    pergunta_atual = next(
                        p for p in perguntas
                        if p["id"] == id_pergunta_selecionada
                    )


                    st.divider()

                    # ------------------------------------------------------
                    # TIPO ATUAL
                    # ------------------------------------------------------

                    mapa_tipo_inv = {
                        "texto_curto": "Resposta curta",
                        "texto_longo": "Resposta longa",
                        "numero": "Número",
                        "multipla_escolha": "Múltipla escolha",
                        "escolha_unica": "Escolha única",
                        "titulo": "Título",
                        "subtitulo": "Subtítulo",
                        "paragrafo": "Parágrafo"
                    }

                    tipo_legivel = mapa_tipo_inv.get(pergunta_atual["tipo"], pergunta_atual["tipo"])

                    tipo = st.selectbox(
                        "Tipo de pergunta",
                        list(mapa_tipo_inv.values()),
                        index=list(mapa_tipo_inv.values()).index(tipo_legivel),
                        key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_tipo"
                    )

                    # ------------------------------------------------------
                    # CAMPOS DINÂMICOS
                    # ------------------------------------------------------

                    mapa_tipo = {
                        "Resposta curta": "texto_curto",
                        "Resposta longa": "texto_longo",
                        "Número": "numero",
                        "Múltipla escolha": "multipla_escolha",
                        "Escolha única": "escolha_unica",
                        "Título": "titulo",
                        "Subtítulo": "subtitulo",
                        "Parágrafo": "paragrafo"
                    }

                    tipo_db = mapa_tipo[tipo]

                    label_texto = "Texto da pergunta"
                    if tipo_db == "titulo":
                        label_texto = "Texto do título"
                    elif tipo_db == "subtitulo":
                        label_texto = "Texto do subtítulo"
                    elif tipo_db == "paragrafo":
                        label_texto = "Texto do parágrafo"

                    if tipo_db == "paragrafo":
                        texto = st.text_area(
                            label_texto,
                            value=pergunta_atual.get("pergunta", ""),
                            key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['ordem']}_texto_area"
                        )
                    else:
                        texto = st.text_input(
                            label_texto,
                            value=pergunta_atual.get("pergunta", ""),
                            key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_texto"
                        )

                    opcoes = st.text_area(
                        "Opções (uma por linha)",
                        value="\n".join(pergunta_atual.get("opcoes", [])),
                        key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_opcoes"
                    ).split("\n")

                    st.write("")

                    # ------------------------------------------------------
                    # BOTÕES DE AÇÃO
                    # ------------------------------------------------------

                    with st.container(horizontal=True):

                        # -------- SALVAR --------
                        if st.button(
                            "Salvar alterações",
                            type="primary",
                            icon=":material/save:",
                            key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_salvar"
                        ):
                            if not texto.strip():
                                st.error("O texto não pode ficar vazio.")
                            elif tipo_db in ["multipla_escolha", "escolha_unica"] and not any(o.strip() for o in opcoes):
                                st.error("Informe pelo menos uma opção.")
                            else:
                                nova = {
                                    "id": pergunta_atual["id"],
                                    "tipo": tipo_db,
                                    "ordem": pergunta_atual["ordem"],
                                    "pergunta": texto.strip()
                                }

                                if tipo_db in ["multipla_escolha", "escolha_unica"]:
                                    nova["opcoes"] = [o.strip() for o in opcoes if o.strip()]

                                perguntas_atualizadas = [
                                    nova if p.get("id") == pergunta_atual["id"] else p
                                    for p in perguntas
                                ]

                                colecao_editais.update_one(
                                    {"_id": edital["_id"]},
                                    {"$set": {
                                        "estagios.$[e].perguntas_estagio": perguntas_atualizadas
                                    }},
                                    array_filters=[
                                        {"e.id": estagio["id"]}
                                    ]
                                )

                                st.toast(
                                    "Pergunta atualizada com sucesso.",
                                    icon=":material/check:"
                                )
                                time.sleep(3)
                                st.rerun()

                        # -------- EXCLUIR --------
                        if st.button(
                            "Excluir pergunta",
                            icon=":material/delete:",
                            key=f"{codigo_edital}_{estagio['id']}_{pergunta_atual['id']}_excluir"
                        ):
                            perguntas_filtradas = [
                                p for p in perguntas
                                if p.get("id") != pergunta_atual["id"]
                            ]

                            colecao_editais.update_one(
                                {"_id": edital["_id"]},
                                {"$set": {
                                    "estagios.$[e].perguntas_estagio": perguntas_filtradas
                                }},
                                array_filters=[
                                    {"e.id": estagio["id"]}
                                ]
                            )

                            st.toast(
                                "Pergunta excluída com sucesso.",
                                icon=":material/check:"
                            )
                            time.sleep(3)
                            st.rerun()




            ###################################################################################################
            # REORDENAR PERGUNTAS
            ###################################################################################################

            elif acao == "Reordenar perguntas":

                if not perguntas:
                    st.caption("Nenhuma pergunta para reordenar.")
                else:
                    mapa_reordenacao = {
                        f"{p['ordem']}. {p['pergunta']}" + ("\u200b" * indice): p["id"]
                        for indice, p in enumerate(perguntas)
                    }

                    nova_ordem = sort_items(
                        items=list(mapa_reordenacao.keys()),
                        direction="vertical"
                    )

                    if st.button(
                        "Salvar nova ordem",
                        type="primary",
                        icon=":material/save:",
                        key=f"{codigo_edital}_{estagio['id']}_reordenar"
                    ):
                        novas = []
                        for i, item in enumerate(nova_ordem, start=1):
                            id_pergunta = mapa_reordenacao[item]

                            p = next(
                                p for p in perguntas
                                if p["id"] == id_pergunta
                            )

                            p["ordem"] = i
                            novas.append(p)

                        colecao_editais.update_one(
                            {"_id": edital["_id"]},
                            {"$set": {
                                "estagios.$[e].perguntas_estagio": novas
                            }},
                            array_filters=[
                                {"e.id": estagio["id"]}
                            ]
                        )

                        st.toast(
                            "Ordem atualizada com sucesso.",
                            icon=":material/check:",
                            duration=6
                        )
                        time.sleep(3)
                        st.rerun()




            ###############################################################################################
            # SELECIONAR AVALIADORES DO ESTÁGIO
            ###############################################################################################
            elif acao == "Selecionar avaliadores":

                st.write('')

                st.markdown("##### Selecione as pessoas que irão avaliar este estágio:")

                # Busca pessoas ativas
                pessoas_ativas = list(
                    db.pessoas.find(
                        {"status": "ativo"},
                        {"nome_completo": 1, "editais": 1}
                    )
                )

                if not pessoas_ativas:
                    st.caption("Nenhuma pessoa ativa encontrada.")
                else:
                    selecao_ui = {}

                    for pessoa in pessoas_ativas:
                        pessoa_id = str(pessoa["_id"])

                        # Verifica se a pessoa já está vinculada ao estágio
                        editais_pessoa = pessoa.get("editais", [])

                        edital_pessoa = next(
                            (e for e in editais_pessoa if e["id_edital"] == id_edital),
                            None
                        )

                        estagios_pessoa = edital_pessoa.get("estagios", []) if edital_pessoa else []

                        ja_vinculado = any(
                            e.get("id_estagio") == estagio["id"]
                            for e in estagios_pessoa
                        )

                        key_checkbox = f"dist_{pessoa_id}_{codigo_edital}_{estagio['id']}"

                        marcado = st.checkbox(
                            pessoa["nome_completo"],
                            value=ja_vinculado,
                            key=key_checkbox
                        )

                        selecao_ui[pessoa_id] = {
                            "marcado": marcado,
                            "marcado_inicial": ja_vinculado,
                            "_id": pessoa["_id"]
                        }

                    st.write("")

                    if st.button(
                        "Salvar avaliadores(as)",
                        type="primary",
                        icon=":material/save:",
                        key=f"salvar_avaliadores_{codigo_edital}_{estagio['id']}"
                    ):
                        for pessoa_id, dados in selecao_ui.items():

                            marcado = dados["marcado"]
                            marcado_inicial = dados["marcado_inicial"]
                            pessoa_mongo_id = dados["_id"]

                            # Marcado agora → adiciona
                            if marcado and not marcado_inicial:

                                # Garante edital
                                db.pessoas.update_one(
                                    {
                                        "_id": pessoa_mongo_id,
                                        "editais.id_edital": {"$ne": id_edital}
                                    },
                                    {"$push": {
                                        "editais": {
                                            "id_edital": id_edital,
                                            "estagios": []
                                        }
                                    }}
                                )

                                # Adiciona estágio
                                db.pessoas.update_one(
                                    {
                                        "_id": pessoa_mongo_id,
                                        "editais.id_edital": id_edital,
                                        "editais.estagios.id_estagio": {"$ne": estagio["id"]}
                                    },
                                    {"$push": {
                                        "editais.$.estagios": {
                                            "id_estagio": estagio["id"],
                                            "nome_estagio": estagio["nome_estagio"],
                                            "projetos": []
                                        }
                                    }}
                                )

                            # Desmarcado agora → remove
                            if not marcado and marcado_inicial:
                                db.pessoas.update_one(
                                    {"_id": pessoa_mongo_id},
                                    {"$pull": {
                                        "editais.$[e].estagios": {
                                            "id_estagio": estagio["id"]
                                        }
                                    }},
                                    array_filters=[
                                        {"e.id_edital": id_edital}
                                    ]
                                )

                        st.toast(
                            "Avaliadores(as) atualizados com sucesso.",
                            icon=":material/check:",
                            duration=6
                        )








            ###############################################################################################
            # DISTRIBUIR PROJETOS DO ESTÁGIO
            ###############################################################################################
            elif acao == "Distribuir projetos":

                st.write('')

                ###################################################################################################
                # BUSCA TODOS OS PROJETOS DO EDITAL
                ###################################################################################################

                projetos = list(
                    db.projetos.find(
                        {"id_edital": id_edital},
                        {"codigo_recebimento": 1}
                    )
                )

                # Organiza os projetos pelo código de recebimento.
                projetos_por_id = {
                    str(p["_id"]): p["codigo_recebimento"]
                    for p in projetos
                }

                lista_projetos = sorted(
                    projetos_por_id.keys(),
                    key=lambda projeto_id: projetos_por_id[projeto_id]
                )

                ###################################################################################################
                # BUSCA TODAS AS PESSOAS SELECIONADAS PARA ESSE ESTÁGIO
                ###################################################################################################
                pessoas_estagio = list(
                    db.pessoas.find(
                        {
                            "editais.id_edital": id_edital,
                            "editais.estagios.id_estagio": estagio["id"]
                        },
                        {"nome_completo": 1, "editais": 1}
                    )
                )

                if not pessoas_estagio:
                    st.caption("Nenhum avaliador selecionado para este estágio.")
                else:
                    ################################################################################################
                    # COLUNAS PRINCIPAIS
                    ################################################################################################
                    col1, col2, col3 = st.columns([4, 2, 2])

                    ################################################################################################
                    # COLUNA 1 — DISTRIBUIÇÃO POR PESSOA
                    ################################################################################################
                    with col1:
                        st.write("##### Distribuição de projetos")

                        # Guarda seleção atual para atualizar placares
                        distribuicao_atual = {}

                        for pessoa in pessoas_estagio:

                            st.write('')

                            nome = pessoa["nome_completo"]
                            pessoa_id = pessoa["_id"]

                            # Busca projetos já atribuídos
                            edital_pessoa = next(
                                e for e in pessoa["editais"]
                                if e["id_edital"] == id_edital
                            )

                            estagio_pessoa = next(
                                e for e in edital_pessoa["estagios"]
                                if e.get("id_estagio") == estagio["id"]
                            )

                            projetos_atual = estagio_pessoa.get("projetos", [])


                            # Multiselect com IDs como valores e códigos como rótulos.
                            selecionados = st.multiselect(
                                f"{nome}",
                                options=lista_projetos,
                                default=[
                                    str(projeto_id)
                                    for projeto_id in projetos_atual
                                ],
                                format_func=lambda projeto_id: projetos_por_id.get(
                                    str(projeto_id),
                                    str(projeto_id)
                                ),
                                key=f"multi_{pessoa_id}_{estagio['id']}"
                            )

                            # Botão salvar por pessoa
                            if st.button(
                                "Salvar",
                                icon=":material/save:",
                                # type="tertiary",
                                key=f"salvar_proj_{pessoa_id}_{estagio['id']}"
                            ):
                                # Atualiza projetos da pessoa
                                db.pessoas.update_one(
                                    {"_id": pessoa_id},
                                    {"$set": {
                                        "editais.$[e].estagios.$[s].projetos": selecionados
                                    }},
                                    array_filters=[
                                        {"e.id_edital": id_edital},
                                        {"s.id_estagio": estagio["id"]}
                                    ]
                                )

                                # Placeholder para mensagem temporária
                                msg = st.empty()

                                msg.toast(
                                    f"Projetos salvos para {nome}.",
                                    icon=":material/check:"
                                )

                                time.sleep(3)
                                msg.empty()


                            # Guarda para placar
                            distribuicao_atual[nome] = selecionados

                    ################################################################################################
                    # FUNÇÕES AUXILIARES DE PLACAR (em memória)
                    ################################################################################################
                    def calcular_placar_projetos(distrib):
                        placar = {p: 0 for p in lista_projetos}
                        for projetos in distrib.values():
                            for p in projetos:
                                placar[p] += 1
                        return placar

                    def calcular_placar_pessoas(distrib):
                        return {
                            nome: len(projetos)
                            for nome, projetos in distrib.items()
                        }

                    ################################################################################################
                    # COLUNA 2 — PLACAR DE PROJETOS
                    ################################################################################################
                    with col2:
                        st.write("##### Avaliadores(as) por Projeto")

                        placar_projetos = calcular_placar_projetos(distribuicao_atual)

                        for projeto_id, total in placar_projetos.items():

                            # Sempre cria 2 subcolunas por linha.
                            sub1, sub2 = st.columns([3, 1])

                            # Código do projeto.
                            sub1.write(projetos_por_id.get(projeto_id, projeto_id))

                            # Total de avaliadores
                            sub2.write(str(total))



                    ################################################################################################
                    # COLUNA 3 — PLACAR DE AVALIADORES(AS)
                    ################################################################################################
                    with col3:
                        st.write("##### Projetos por Avaliador(a)")

                        placar_pessoas = calcular_placar_pessoas(distribuicao_atual)

                        # Ordena do maior para o menor
                        placar_ordenado = sorted(
                            placar_pessoas.items(),
                            key=lambda x: x[1],
                            reverse=True
                        )

                        for nome, total in placar_ordenado:

                            # Sempre cria 2 subcolunas por linha
                            sub1, sub2 = st.columns([3, 1])

                            # Nome da pessoa
                            sub1.write(nome)

                            # Total de projetos atribuídos
                            sub2.write(str(total))




