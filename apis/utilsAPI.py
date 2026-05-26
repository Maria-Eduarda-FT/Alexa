from datetime import datetime

DIAS_SEMANA = [
    "Segunda-feira", "Terça-feira", "Quarta-feira",
    "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"
]

MESES = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]


def get_time(cmd):
    agora = datetime.now()
    return f"Agora são {agora.strftime('%H:%M')}"


def get_date(cmd):
    agora = datetime.now()
    dia_semana = DIAS_SEMANA[agora.weekday()]
    mes = MESES[agora.month]
    return f"Hoje é {dia_semana}, {agora.day} de {mes} de {agora.year}"