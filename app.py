import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import plotly.express as px
import plotly.graph_objects as go
from fpdf import FPDF
import base64

# ==========================================
# Configuração da Página e Banco de Dados
# ==========================================
st.set_page_config(page_title="LoadTracker Pro", page_icon="🏋️", layout="wide", initial_sidebar_state="expanded")

def init_db():
    conn = sqlite3.connect('loadtracker.db', check_same_thread=False)
    c = conn.cursor()
    
    # Tabelas
    c.execute('''CREATE TABLE IF NOT EXISTS students 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, age INTEGER, weight REAL, goal TEXT, experience TEXT, created_at TIMESTAMP)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS exercises 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT)''')
                 
    c.execute('''CREATE TABLE IF NOT EXISTS logs 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER, exercise_name TEXT, date TIMESTAMP, total_volume REAL, max_load REAL)''')
                 
    c.execute('''CREATE TABLE IF NOT EXISTS sets 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, log_id INTEGER, weight REAL, reps INTEGER, rpe INTEGER)''')
    
    # Popular exercícios padrão se vazio
    c.execute("SELECT COUNT(*) FROM exercises")
    if c.fetchone()[0] == 0:
        default_exercises = [
            ('Supino Reto', 'Peito'), ('Agachamento Livre', 'Pernas'), ('Levantamento Terra', 'Costas/Pernas'),
            ('Desenvolvimento Militar', 'Ombros'), ('Remada Curvada', 'Costas'), ('Puxada Pulley', 'Costas'),
            ('Leg Press 45', 'Pernas'), ('Rosca Direta', 'Bíceps'), ('Tríceps Corda', 'Tríceps')
        ]
        c.executemany("INSERT INTO exercises (name, category) VALUES (?, ?)", default_exercises)
        
    conn.commit()
    return conn

conn = init_db()

# ==========================================
# Funções Auxiliares (PDF)
# ==========================================
def create_pdf_report(student_name, goal, logs_df):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 20)
    pdf.set_text_color(255, 99, 33) # Laranja
    pdf.cell(200, 10, txt="LoadTracker Pro - Relatório de Progresso", ln=True, align='C')
    
    pdf.set_font("Arial", size=12)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(10)
    pdf.cell(200, 10, txt=f"Aluno: {student_name}", ln=True)
    pdf.cell(200, 10, txt=f"Objetivo: {goal}", ln=True)
    pdf.cell(200, 10, txt=f"Data: {datetime.now().strftime('%d/%m/%Y')}", ln=True)
    
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(40, 10, 'Data', 1)
    pdf.cell(70, 10, 'Exercício', 1)
    pdf.cell(40, 10, 'Carga Máx (kg)', 1)
    pdf.cell(40, 10, 'Volume (kg)', 1)
    pdf.ln()
    
    pdf.set_font("Arial", size=10)
    for _, row in logs_df.head(15).iterrows():
        pdf.cell(40, 10, str(row['date'])[:10], 1)
        pdf.cell(70, 10, str(row['exercise_name']), 1)
        pdf.cell(40, 10, str(row['max_load']), 1)
        pdf.cell(40, 10, str(row['total_volume']), 1)
        pdf.ln()
        
    return pdf.output(dest="S").encode("latin-1")

# ==========================================
# Interface Principal
# ==========================================
st.sidebar.title("🏋️ LoadTracker Pro")
menu = st.sidebar.radio("Navegação", ["Dashboard", "Detalhes do Aluno", "Registrar Treino"])

if menu == "Dashboard":
    st.header("Dashboard de Alunos")
    
    # Métricas
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM students")
    total_students = c.fetchone()[0]
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Total de Alunos", total_students)
    col2.metric("Alunos Ativos", total_students)
    col3.metric("Taxa de Retenção", "95%")
    
    st.divider()
    
    # Cadastro de Novo Aluno
    with st.expander("➕ Cadastrar Novo Aluno"):
        with st.form("new_student_form"):
            s_name = st.text_input("Nome Completo")
            col_a, col_b = st.columns(2)
            s_age = col_a.number_input("Idade", min_value=10, max_value=100, step=1)
            s_weight = col_b.number_input("Peso (kg)", min_value=30.0, max_value=200.0, step=0.1)
            s_exp = st.selectbox("Experiência", ["Iniciante", "Intermediário", "Avançado"])
            s_goal = st.text_input("Objetivo (ex: Hipertrofia)")
            
            if st.form_submit_button("Salvar Aluno"):
                if s_name:
                    c.execute("INSERT INTO students (name, age, weight, goal, experience, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                              (s_name, s_age, s_weight, s_goal, s_exp, datetime.now()))
                    conn.commit()
                    st.success(f"Aluno {s_name} cadastrado com sucesso!")
                    st.rerun()
                else:
                    st.error("O nome é obrigatório.")

    # Lista de Alunos
    st.subheader("Seus Alunos")
    students_df = pd.read_sql_query("SELECT id, name, goal, experience, weight FROM students ORDER BY created_at DESC", conn)
    if not students_df.empty:
        st.dataframe(students_df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum aluno cadastrado ainda.")

elif menu == "Detalhes do Aluno":
    st.header("Análise e Histórico")
    
    students_df = pd.read_sql_query("SELECT id, name, goal FROM students", conn)
    if students_df.empty:
        st.warning("Cadastre um aluno primeiro no Dashboard.")
    else:
        student_dict = dict(zip(students_df['name'], students_df['id']))
        selected_student_name = st.selectbox("Selecione o Aluno", list(student_dict.keys()))
        student_id = student_dict[selected_student_name]
        student_goal = students_df[students_df['name'] == selected_student_name]['goal'].values[0]
        
        tab1, tab2 = st.tabs(["📈 Evolução (Analytics)", "📋 Histórico de Treinos"])
        
        logs_df = pd.read_sql_query(f"SELECT * FROM logs WHERE student_id = {student_id} ORDER BY date DESC", conn)
        
        with tab1:
            if logs_df.empty:
                st.info("Nenhum treino registrado para este aluno.")
            else:
                exercises_logged = logs_df['exercise_name'].unique()
                selected_ex = st.selectbox("Selecione o Exercício para Análise", exercises_logged)
                
                ex_data = logs_df[logs_df['exercise_name'] == selected_ex].sort_values('date')
                
                if not ex_data.empty:
                    # Gráfico de Linha: Progressão de Carga
                    fig_load = px.line(ex_data, x='date', y='max_load', markers=True, 
                                       title=f"Progressão de Carga Máxima - {selected_ex}",
                                       labels={'max_load': 'Carga Máxima (kg)', 'date': 'Data'})
                    fig_load.update_traces(line_color='#ff6321')
                    st.plotly_chart(fig_load, use_container_width=True)
                    
                    # Gráfico de Barras: Volume Total
                    fig_vol = px.bar(ex_data, x='date', y='total_volume',
                                     title=f"Volume Total por Sessão - {selected_ex}",
                                     labels={'total_volume': 'Volume (kg)', 'date': 'Data'})
                    fig_vol.update_traces(marker_color='#3b82f6')
                    st.plotly_chart(fig_vol, use_container_width=True)
                    
                    # Comparativo
                    st.subheader("Comparativo de Evolução")
                    col_start, col_end = st.columns(2)
                    dates_available = ex_data['date'].tolist()
                    start_date = col_start.selectbox("Ponto de Partida", dates_available, index=0)
                    end_date = col_end.selectbox("Ponto Atual", dates_available, index=len(dates_available)-1)
                    
                    start_stats = ex_data[ex_data['date'] == start_date].iloc[0]
                    end_stats = ex_data[ex_data['date'] == end_date].iloc[0]
                    
                    load_diff = ((end_stats['max_load'] - start_stats['max_load']) / start_stats['max_load']) * 100 if start_stats['max_load'] > 0 else 0
                    vol_diff = ((end_stats['total_volume'] - start_stats['total_volume']) / start_stats['total_volume']) * 100 if start_stats['total_volume'] > 0 else 0
                    
                    mc1, mc2 = st.columns(2)
                    mc1.metric("Ganho de Força (Carga Máx)", f"{end_stats['max_load']} kg", f"{load_diff:.1f}%")
                    mc2.metric("Aumento de Volume", f"{end_stats['total_volume']} kg", f"{vol_diff:.1f}%")

        with tab2:
            st.subheader("Logs Recentes")
            if not logs_df.empty:
                # Botões de Exportação
                col_pdf, col_wpp = st.columns([1, 4])
                pdf_bytes = create_pdf_report(selected_student_name, student_goal, logs_df)
                col_pdf.download_button(label="📄 Baixar PDF", data=pdf_bytes, file_name=f"Relatorio_{selected_student_name}.pdf", mime="application/pdf")
                
                st.dataframe(logs_df[['date', 'exercise_name', 'max_load', 'total_volume']], use_container_width=True, hide_index=True)
                
                # Opção de Excluir Log (Funcionalidade solicitada)
                st.divider()
                st.write("Excluir um registro incorreto:")
                log_to_delete = st.selectbox("Selecione o ID do Log para excluir", logs_df['id'].tolist())
                if st.button("🗑️ Excluir Log Selecionado", type="primary"):
                    c = conn.cursor()
                    c.execute(f"DELETE FROM logs WHERE id = {log_to_delete}")
                    c.execute(f"DELETE FROM sets WHERE log_id = {log_to_delete}")
                    conn.commit()
                    st.success("Log excluído com sucesso!")
                    st.rerun()
            else:
                st.info("Nenhum log encontrado.")

elif menu == "Registrar Treino":
    st.header("📝 Registrar Novo Treino")
    
    students_df = pd.read_sql_query("SELECT id, name FROM students", conn)
    exercises_df = pd.read_sql_query("SELECT id, name, category FROM exercises", conn)
    
    if students_df.empty:
        st.warning("Cadastre um aluno primeiro.")
    else:
        student_dict = dict(zip(students_df['name'], students_df['id']))
        ex_dict = dict(zip(exercises_df['name'], exercises_df['id']))
        
        selected_student = st.selectbox("Aluno", list(student_dict.keys()))
        selected_ex = st.selectbox("Exercício", list(ex_dict.keys()))
        
        st.subheader("Séries")
        # Usando o data_editor do Streamlit para criar uma tabela editável de séries
        default_sets = pd.DataFrame([{"Peso (kg)": 0.0, "Repetições": 0, "RPE (1-10)": 0}])
        
        edited_sets = st.data_editor(default_sets, num_rows="dynamic", use_container_width=True)
        
        if st.button("💾 Salvar Log de Treino", type="primary"):
            if not edited_sets.empty and edited_sets["Peso (kg)"].sum() > 0:
                student_id = student_dict[selected_student]
                
                # Cálculos
                max_load = edited_sets["Peso (kg)"].max()
                total_volume = (edited_sets["Peso (kg)"] * edited_sets["Repetições"]).sum()
                
                c = conn.cursor()
                # Inserir Log
                c.execute("INSERT INTO logs (student_id, exercise_name, date, total_volume, max_load) VALUES (?, ?, ?, ?, ?)",
                          (student_id, selected_ex, datetime.now(), total_volume, max_load))
                log_id = c.lastrowid
                
                # Inserir Sets
                for _, row in edited_sets.iterrows():
                    c.execute("INSERT INTO sets (log_id, weight, reps, rpe) VALUES (?, ?, ?, ?)",
                              (log_id, row["Peso (kg)"], row["Repetições"], row["RPE (1-10)"]))
                
                conn.commit()
                st.success(f"Treino de {selected_ex} salvo para {selected_student}!")
            else:
                st.error("Adicione pelo menos uma série válida com peso.")
