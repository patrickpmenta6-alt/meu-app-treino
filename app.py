import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import plotly.express as px
from fpdf import FPDF
import io

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(page_title="Personal Load Tracker", layout="wide")

# --- CONEXÃO COM BANCO DE DADOS ---
conn = sqlite3.connect('treinos_data.db', check_same_thread=False)
c = conn.cursor()

# Criar tabelas se não existirem
c.execute('''CREATE TABLE IF NOT EXISTS alunos 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT, idade INTEGER, objetivo TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS cargas 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER, data TEXT, 
              exercicio TEXT, peso REAL, series INTEGER, reps INTEGER)''')
conn.commit()

# --- FUNÇÕES AUXILIARES ---
def gerar_pdf(aluno_nome, df_aluno):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(190, 10, f"Relatorio de Evolucao: {aluno_nome}", ln=True, align='C')
    pdf.set_font("Arial", size=12)
    pdf.ln(10)
    
    for index, row in df_aluno.iterrows():
        texto = f"{row['data']} - {row['exercicio']}: {row['peso']}kg ({row['series']}x{row['reps']})"
        pdf.cell(190, 10, texto, ln=True)
    
    return pdf.output(dest='S').encode('latin-1')

# --- INTERFACE ---
st.title("🏋️ Personal Load Tracker")

menu = ["Registrar Aluno", "Lançar Carga", "Evolução e Gráficos"]
choice = st.sidebar.selectbox("Navegação", menu)

# 1. REGISTRAR ALUNO
if choice == "Registrar Aluno":
    st.subheader("Cadastro de Novo Aluno")
    with st.form("form_aluno"):
        nome = st.text_input("Nome do Aluno")
        idade = st.number_input("Idade", min_value=12, max_value=90)
        objetivo = st.text_input("Objetivo (ex: Hipertrofia, Perda de Peso)")
        btn = st.form_submit_button("Salvar Aluno")
        
        if btn and nome:
            c.execute("INSERT INTO alunos (nome, idade, objetivo) VALUES (?,?,?)", (nome, idade, objetivo))
            conn.commit()
            st.success(f"Aluno {nome} cadastrado!")

# 2. LANÇAR CARGA
elif choice == "Lançar Carga":
    st.subheader("Registro de Treino")
    alunos = pd.read_sql("SELECT * FROM alunos", conn)
    
    if not alunos.empty:
        aluno_sel = st.selectbox("Selecione o Aluno", alunos['nome'].tolist())
        aluno_id = alunos[alunos['nome'] == aluno_sel]['id'].values[0]
        
        col1, col2 = st.columns(2)
        with col1:
            exercicio = st.selectbox("Exercício", ["Supino Reto", "Agachamento", "Levantamento Terra", "Leg Press", "Desenvolvimento"])
            peso = st.number_input("Carga (kg)", min_value=0.0, step=0.5)
        with col2:
            series = st.number_input("Séries", min_value=1, step=1)
            reps = st.number_input("Repetições", min_value=1, step=1)
            data = st.date_input("Data", datetime.now())

        if st.button("Registrar Carga"):
            c.execute("INSERT INTO cargas (aluno_id, data, exercicio, peso, series, reps) VALUES (?,?,?,?,?,?)",
                      (int(aluno_id), data.strftime("%Y-%m-%d"), exercicio, peso, series, reps))
            conn.commit()
            st.info("Carga registrada com sucesso!")
    else:
        st.warning("Cadastre um aluno primeiro.")

# 3. EVOLUÇÃO E GRÁFICOS
elif choice == "Evolução e Gráficos":
    st.subheader("Análise de Desempenho")
    alunos = pd.read_sql("SELECT * FROM alunos", conn)
    
    if not alunos.empty:
        aluno_sel = st.selectbox("Aluno", alunos['nome'].tolist())
        aluno_id = alunos[alunos['nome'] == aluno_sel]['id'].values[0]
        
        df_cargas = pd.read_sql(f"SELECT * FROM cargas WHERE aluno_id={aluno_id} ORDER BY data ASC", conn)
        
        if not df_cargas.empty:
            # Gráfico
            fig = px.line(df_cargas, x="data", y="peso", color="exercicio", title="Evolução de Cargas (kg)")
            st.plotly_chart(fig, use_container_width=True)
            
            # Comparação Ponto de Partida vs Atual
            st.divider()
            exercicios_unicos = df_cargas['exercicio'].unique()
            for ex in exercicios_unicos:
                df_ex = df_cargas[df_cargas['exercicio'] == ex]
                if len(df_ex) >= 2:
                    inicial = df_ex.iloc[0]['peso']
                    atual = df_ex.iloc[-1]['peso']
                    diff = atual - inicial
                    perc = (diff / inicial) * 100 if inicial > 0 else 0
                    st.metric(label=f"Evolução no {ex}", value=f"{atual} kg", delta=f"{diff} kg ({perc:.1f}%)")

            # Relatório PDF
            st.divider()
            pdf_data = gerar_pdf(aluno_sel, df_cargas)
            st.download_button(label="📄 Baixar Relatório em PDF", data=pdf_data, file_name=f"evolucao_{aluno_sel}.pdf", mime="application/pdf")
        else:
            st.info("Nenhum treino registrado para este aluno.")