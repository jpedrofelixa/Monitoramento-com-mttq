#pip install typing_extensions
#pip install aiomqtt
#pip install flask
#pip install mysql-connector-python
#pip install pandas
#pip install plotly
#pip install psutil
#pip install wmi
#pip install pywin32

import asyncio
import sys
import os
from aiomqtt import Client
import json
import mysql.connector
from flask import Flask, render_template
from markupsafe import Markup
import pandas as pd
import plotly.graph_objs as go
import plotly.io as pio
import threading
import psutil
import wmi
import subprocess
import time

# Corrigir o loop no Windows
if sys.platform.lower() == "win32" or os.name.lower() == "nt":
    from asyncio import set_event_loop_policy, WindowsSelectorEventLoopPolicy
    set_event_loop_policy(WindowsSelectorEventLoopPolicy())

# Configurações do MQTT
TOPIC = 'Estufa'
BROKER = 'broker.hivemq.com'
PORT = 1883

# Carrega o flask como objeto
app = Flask(__name__)

# ==================== FUNÇÕES DO BANCO DE DADOS ====================

def buscar_dados():
    """Busca dados de temperatura e umidade da estufa no banco"""
    conexao = mysql.connector.connect(
        host="localhost",
        user="root",
        password="1410",
        database="mqtt_estufa"
    )
    consulta = """
        SELECT dado_data, dado_temp, dado_umid
        FROM dados_estufa
        ORDER BY dado_data
    """
    df = pd.read_sql(consulta, conexao)
    conexao.close()
    return df

def buscar_dados_hardware():
    """Busca dados de monitoramento de hardware no banco"""
    conexao = mysql.connector.connect(
        host="localhost",
        user="root",
        password="1410",
        database="mqtt_estufa"
    )
    consulta = """
        SELECT hw_data, hw_cpu_uso, hw_memoria_uso, hw_cpu_temp, hw_gpu_temp
        FROM dados_hardware
        ORDER BY hw_data
    """
    df = pd.read_sql(consulta, conexao)
    conexao.close()
    return df

def inserir_mysql(timestamp, temperatura, umidade):
    """Insere dados da estufa no banco de dados"""
    try:
        conexao = mysql.connector.connect(
            host="localhost",
            user="root",
            password="1410",
            database="mqtt_estufa"
        )
        cursor = conexao.cursor()
        sql = """
        INSERT INTO dados_estufa (dado_data, dado_temp, dado_umid)
        VALUES (%s, %s, %s)
        """
        valores = (timestamp, temperatura, umidade)
        cursor.execute(sql, valores)
        conexao.commit()
        print("Dados da estufa inseridos no MySQL com sucesso!")
    except mysql.connector.Error as erro:
        print(f"Erro ao inserir dados da estufa no MySQL: {erro}")
    finally:
        if conexao.is_connected():
            cursor.close()
            conexao.close()

def inserir_hardware_mysql(timestamp, cpu_uso, memoria_uso, cpu_temp, gpu_temp):
    """Insere dados de hardware no banco de dados"""
    try:
        conexao = mysql.connector.connect(
            host="localhost",
            user="root",
            password="1410",
            database="mqtt_estufa"
        )
        cursor = conexao.cursor()
        sql = """
        INSERT INTO dados_hardware (hw_data, hw_cpu_uso, hw_memoria_uso, hw_cpu_temp, hw_gpu_temp)
        VALUES (%s, %s, %s, %s, %s)
        """
        valores = (timestamp, cpu_uso, memoria_uso, cpu_temp, gpu_temp)
        cursor.execute(sql, valores)
        conexao.commit()
        print("Dados de hardware inseridos no MySQL com sucesso!")
    except mysql.connector.Error as erro:
        print(f"Erro ao inserir dados de hardware no MySQL: {erro}")
    finally:
        if conexao.is_connected():
            cursor.close()
            conexao.close()

# ==================== FUNÇÕES DE GRÁFICOS ====================

def gerar_grafico(df):
    """Gera gráfico de temperatura e umidade da estufa"""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['dado_data'],
        y=df['dado_temp'],
        mode='lines+markers',
        name='Temperatura (°C)',
        line=dict(width=4)
    ))
    fig.add_trace(go.Scatter(
        x=df['dado_data'],
        y=df['dado_umid'],
        mode='lines+markers',
        name='Umidade (%)',
        line=dict(width=4)
    ))
    fig.update_layout(
        title='Temperatura e Umidade ao longo do tempo',
        xaxis_title='Data',
        yaxis_title='Valor',
        plot_bgcolor='#23272e',
        paper_bgcolor='#111215',
        font=dict(color='#e6eef6'),
        legend=dict(font=dict(size=24))
    )
    return pio.to_html(fig, full_html=False)

def gerar_grafico_hardware(df):
    """Gera gráfico de uso de CPU e Memória"""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['hw_data'],
        y=df['hw_cpu_uso'],
        mode='lines+markers',
        name='CPU (%)',
        line=dict(width=4)
    ))
    fig.add_trace(go.Scatter(
        x=df['hw_data'],
        y=df['hw_memoria_uso'],
        mode='lines+markers',
        name='Memória (%)',
        line=dict(width=4)
    ))
    fig.update_layout(
        title='Uso de CPU e Memória ao longo do tempo',
        xaxis_title='Data',
        yaxis_title='Uso (%)',
        plot_bgcolor='#23272e',
        paper_bgcolor='#111215',
        font=dict(color='#e6eef6'),
        legend=dict(font=dict(size=24))
    )
    return pio.to_html(fig, full_html=False)

def gerar_grafico_temperaturas(df):
    """Gera gráfico de temperaturas do hardware"""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['hw_data'],
        y=df['hw_cpu_temp'],
        mode='lines+markers',
        name='CPU Temp (°C)',
        line=dict(width=4)
    ))
    fig.add_trace(go.Scatter(
        x=df['hw_data'],
        y=df['hw_gpu_temp'],
        mode='lines+markers',
        name='GPU Temp (°C)',
        line=dict(width=4)
    ))
    fig.update_layout(
        title='Temperaturas do Hardware ao longo do tempo',
        xaxis_title='Data',
        yaxis_title='Temperatura (°C)',
        plot_bgcolor='#23272e',
        paper_bgcolor='#111215',
        font=dict(color='#e6eef6'),
        legend=dict(font=dict(size=24))
    )
    return pio.to_html(fig, full_html=False)

# ==================== FUNÇÕES DE ESTATÍSTICAS ====================

def calcular_estatisticas(df):
    """Calcula estatísticas dos dados da estufa"""
    stats = {
        'umidade_max': df['dado_umid'].max(),
        'umidade_max_data': df.loc[df['dado_umid'].idxmax(), 'dado_data'],
        'umidade_min': df['dado_umid'].min(),
        'umidade_min_data': df.loc[df['dado_umid'].idxmin(), 'dado_data'],
        'temperatura_max': df['dado_temp'].max(),
        'temperatura_max_data': df.loc[df['dado_temp'].idxmax(), 'dado_data'],
        'temperatura_min': df['dado_temp'].min(),
        'temperatura_min_data': df.loc[df['dado_temp'].idxmin(), 'dado_data'],
        'umidade_media': df['dado_umid'].mean(),
        'temperatura_media': df['dado_temp'].mean()
    }
    return stats

def calcular_estatisticas_hardware(df):
    """Calcula estatísticas dos dados de hardware"""
    stats = {
        'cpu_max': df['hw_cpu_uso'].max(),
        'cpu_min': df['hw_cpu_uso'].min(),
        'cpu_media': df['hw_cpu_uso'].mean(),
        'memoria_max': df['hw_memoria_uso'].max(),
        'memoria_min': df['hw_memoria_uso'].min(),
        'memoria_media': df['hw_memoria_uso'].mean(),
        'cpu_temp_max': df['hw_cpu_temp'].max(),
        'gpu_temp_max': df['hw_gpu_temp'].max()
    }
    return stats

# ==================== ROTAS DO FLASK ====================

@app.route('/')
def index():
    """Página inicial"""
    return render_template("index.html")

@app.route('/dashboard')
def dashboard():
    # ----------- Estufa -----------
    df_estufa = buscar_dados()
    grafico_estufa = gerar_grafico(df_estufa)
    stats_estufa = calcular_estatisticas(df_estufa)

    # ----------- Hardware ----------
    df_hw = buscar_dados_hardware()
    grafico_uso = gerar_grafico_hardware(df_hw)
    grafico_temp = gerar_grafico_temperaturas(df_hw)
    stats_hw = calcular_estatisticas_hardware(df_hw)

    return render_template(
        "dashboard.html",
        grafico_estufa=grafico_estufa,
        stats_estufa=stats_estufa,
        grafico_uso=grafico_uso,
        grafico_temp=grafico_temp,
        stats_hw=stats_hw
    )


# ==================== MONITORAMENTO HARDWARE ====================

def start_openhardwaremonitor():
    exe_path = os.path.join(os.getcwd(), "OpenHardwareMonitor.exe")
    if not os.path.exists(exe_path):
        print(f"Arquivo não encontrado: {exe_path}")
        return None
    try:
        process = subprocess.Popen(exe_path)
        print("OpenHardwareMonitor iniciado.")
        return process
    except Exception as e:
        print(f"Erro ao iniciar OpenHardwareMonitor: {e}")
        return None

def get_cpu_usage():
    return psutil.cpu_percent(interval=1)

def get_memory_usage():
    return psutil.virtual_memory().percent

def get_temperatures():
    try:
        w = wmi.WMI(namespace="root\\OpenHardwareMonitor")
        temps = {"CPU": [], "GPU": []}
        for s in w.Sensor():
            if s.SensorType == 'Temperature':
                name = s.Name.lower()
                if "cpu" in name or "core" in name:
                    temps["CPU"].append(s.Value)
                elif "gpu" in name:
                    temps["GPU"].append(s.Value)
        return temps
    except Exception as e:
        print(f"Erro ao obter temperaturas: {e}")
        return {}

def monitorar_hardware():
    process = start_openhardwaremonitor()
    if not process:
        return
    try:
        while True:
            cpu = get_cpu_usage()
            mem = get_memory_usage()
            temps = get_temperatures()
            cpu_temp = sum(temps.get("CPU", [0])) / len(temps.get("CPU", [1]))
            gpu_temp = sum(temps.get("GPU", [0])) / len(temps.get("GPU", [1]))
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"\n=== MONITORAMENTO DE HARDWARE ===\nTimestamp: {timestamp}\nCPU: {cpu}% | Memória: {mem}%\nCPU Temp: {cpu_temp:.2f} °C | GPU Temp: {gpu_temp:.2f} °C")
            inserir_hardware_mysql(timestamp, cpu, mem, cpu_temp, gpu_temp)
            time.sleep(5)
    except KeyboardInterrupt:
        pass
    finally:
        process.terminate()
        print("OpenHardwareMonitor encerrado.")

# ==================== PRINCIPAL ====================

def iniciar_flask():
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)

async def mqtt_main():
    try:
        async with Client(BROKER, PORT) as client:
            await client.subscribe(TOPIC)
            print(f'Subscrito ao tópico {TOPIC}')
            async for msg in client.messages:
                payload = msg.payload.decode()
                try:
                    dados = json.loads(payload)
                    inserir_mysql(
                        dados.get("Timestamp"),
                        dados.get("Temperatura"),
                        dados.get("Umidade")
                    )
                except:
                    print("Erro ao decodificar payload MQTT")
    except Exception as e:
        print(f"Erro MQTT: {e}")

if __name__ == '__main__':
    flask_thread = threading.Thread(target=iniciar_flask, daemon=True)
    flask_thread.start()
    hardware_thread = threading.Thread(target=monitorar_hardware, daemon=True)
    hardware_thread.start()
    asyncio.run(mqtt_main())
