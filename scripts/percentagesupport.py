import sys

import pandas as pd

sys.path.insert(0, "src")
from spm.pipeline import resolve_total_sequences

# Curso/atividade a processar (ajuste conforme necessário).
COURSE, ACTIVITY = 2060, 4

# Carregar o arquivo CSV
df = pd.read_csv(f"./outputs/results/{COURSE}/{ACTIVITY}/top_k.csv", sep=";")

# Base para 100%: total de sequências do (curso, atividade), do mapa autoritativo.
valor_maximo = resolve_total_sequences(COURSE, ACTIVITY)


# Função para extrair média e desvio padrão, calcular a porcentagem e retornar ambos
def calcular_percentual(support):
    if type(support) is not str:
        return f"{(support / valor_maximo * 100):.2f}%"

    # Extrair média e desvio padrão a partir da string
    media_str, desvio_str = support.split(" (+- ")
    media = float(media_str)
    desvio = float(desvio_str.replace(")", ""))

    # Calcular porcentagens
    media_percent = (media / valor_maximo) * 100
    desvio_percent = (desvio / valor_maximo) * 100

    return f"{media_percent:.2f}% (+- {desvio_percent:.2f}%)"


# Aplicar a função para calcular a porcentagem na coluna 's_support'
df["s_support_percent"] = df["s_support"].apply(calcular_percentual)

# Exibir o resultado
# print(df[["s_support", "s_support_percent"]])
df.to_csv(f"./outputs/results/{COURSE}/{ACTIVITY}/top_k_percentages.csv", sep=";", index=False)
