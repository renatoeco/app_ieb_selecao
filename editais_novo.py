import streamlit as st
import time

from funcoes_auxiliares import conectar_mongo_ieb_selecao


###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
###########################################################################################################

db = conectar_mongo_ieb_selecao()
colecao_editais = db.editais


###########################################################################################################
# INTERFACE GRÁFICA
###########################################################################################################

st.logo("images/logo_selecao.png", size="large")

st.header("Novo edital")
st.write('')


###########################################################################################################
# FORMULÁRIO DE CADASTRO
###########################################################################################################

with st.form("form_novo_edital", clear_on_submit=False, border=False):

    codigo_edital = st.text_input("Código do Edital")

    nome_edital = st.text_input("Nome do Edital")

    valor_edital_texto = st.text_input(
        "Valor do edital (R$)",
        value="0,00",
        placeholder="Ex.: 1.234.567,89"
    )

    col1, col2 = st.columns(2)

    data_lancamento = col1.date_input(
        "Data de lançamento",
        value=None,
        format="DD/MM/YYYY"
    )

    data_encerramento = col2.date_input(
        "Data de encerramento",
        value=None,
        format="DD/MM/YYYY"
    )

    endereco_planilha = st.text_input(
        "Endereço da Planilha de Recebimento",
        placeholder="https://docs.google.com/spreadsheets/d/..."
    )

    botao_salvar = st.form_submit_button(
        "Salvar edital",
        type="primary",
        icon=":material/save:"
    )


###########################################################################################################
# VALIDAÇÃO E GRAVAÇÃO DO EDITAL
###########################################################################################################

if botao_salvar:

    if not codigo_edital.strip() or not nome_edital.strip() or not data_lancamento:
        st.error("Preencha o código, o nome e a data de lançamento do edital.")

    else:

        try:

            # Converte o valor monetário para o formato numérico.
            valor_edital = float(
                valor_edital_texto.replace(".", "").replace(",", ".")
            )

            # Extrai o identificador da planilha a partir da URL informada.
            import re

            correspondencia = re.search(
                r"/spreadsheets/d/([a-zA-Z0-9_-]+)",
                endereco_planilha.strip()
            )

            if not correspondencia:
                st.error(
                    "Informe uma URL válida de uma planilha Google Sheets."
                )

            else:

                id_planilha_recebimento = correspondencia.group(1)

                # Estrutura do documento de edital armazenado no MongoDB.
                documento = {
                    "codigo_edital": codigo_edital.strip(),
                    "nome_edital": nome_edital.strip(),
                    "data_lancamento": data_lancamento.strftime("%d/%m/%Y"),
                    "data_encerramento": (
                        data_encerramento.strftime("%d/%m/%Y")
                        if data_encerramento
                        else None
                    ),
                    "id_planilha_recebimento": id_planilha_recebimento,
                    "valor_edital": valor_edital
                }

                colecao_editais.insert_one(documento)

                st.toast(
                    "Edital cadastrado com sucesso.",
                    icon=":material/check:"
                )

                time.sleep(3)
                st.rerun()

        except ValueError:
            st.error("Informe um valor monetário válido.")