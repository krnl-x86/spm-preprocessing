"""Painel conjunto: barras + boxplots de 2060/2 e 2065/1 numa UNICA imagem.

Gera um PNG com quatro paineis empilhados, na ordem usada no artigo:

  (a) barras de padroes por cenario  -> 2060/2
  (b) grade 2x3 de boxplots          -> 2060/2
  (c) barras de padroes por cenario  -> 2065/1
  (d) grade 2x3 de boxplots          -> 2065/1

Os rotulos (a)-(d) sao gravados no topo esquerdo de cada painel. As fontes
das barras estao escaladas para a largura de 18 polegadas do painel conjunto
(as constantes antigas valiam para uma tela de 14): assim, quando o LaTeX
reduzir a imagem para ``\\textwidth``, as anotacoes sobre as barras mantem a
mesma legibilidade impressa da versao em arquivos separados.

Alem do painel conjunto, regenera os pares de arquivos individuais de TODAS
as atividades encontradas em ``outputs/results`` (``patterns_bars_*.png`` e
``boxplots_grid_*.png``), usados no material suplementar.
"""

import os
import json
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

sys.path.insert(0, "src")
from spm.config import SCENERIES_NAMES as sceneries_names

SOURCE = "mining"  # "mining" usa mining_results_; "sceneries" usa results/.../json

# Ordem dos pares (curso, atividade) empilhados no PNG final.
PAIRS = [(2060, 2), (2065, 1)]

FIG_WIDTH = 18.0     # largura unica da figura conjunta (polegadas)
TAG_FONTSIZE = 16    # rotulos (a), (b), (c), (d)

# --- barras: painel baixo e largo + fontes escaladas p/ largura 18 (antes 14) ---
BARS_HEIGHT = 1.8             # altura do painel de barras (1.4 * 18/14)
BARS_ANNOT_FONTSIZE = 14      # numeros sobre as barras (11 * 18/14)
BARS_LABEL_FONTSIZE = 17      # rotulo do eixo x ("Scenario")
BARS_TICK_FONTSIZE = 14       # numeros de cenario / ticks do eixo y
BARS_YHEADROOM = 1.35         # folga no topo p/ a anotacao da barra mais alta
                              # nao invadir a linha superior do eixo

BOX_HEIGHT = 13.0             # altura da grade 2x3 (mantem o visual anterior)

# Variaveis dos boxplots (mesma ordem/rotulos do analysis.py)
VARIABLES = [
    "sequence_size",
    "avg_time_span",
    "i_support",
    "s_support",
    "grade_avg",
    "jaccard_distance",
]


def count_patterns(filepath):
    """Conta padroes somando as listas em chaves ``*_sequences`` do JSON."""
    if not os.path.exists(filepath):
        print(f"[aviso] arquivo nao encontrado: {filepath}")
        return 0
    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)
    total = 0
    for key, value in data.items():
        if key.endswith("_sequences"):
            total += len(value.get("sequences", []))
    return total


def pattern_path(source, course, act, name):
    if source == "mining":
        return os.path.join(
            f"outputs/mining_results/{course}", str(act), f"{name}_mining.json"
        )
    return os.path.join(
        f"outputs/results/{course}", str(act), "json", f"{name}.json"
    )


def prettify(title):
    title = title.replace("_", " ").title()
    title = title.replace("Avg Time Span", "Mean Time Span")
    title = title.replace("I Support", "I-Support")
    title = title.replace("S Support", "Support")
    title = title.replace("Grade Avg", "Mean Grades")
    title = title.replace("Sequence Size", "Pattern Size")
    return title


def draw_bars(ax, sceneries, counts):
    """Painel de barras: baixo e largo, com fontes grandes e legiveis."""
    x = np.arange(len(sceneries))
    bars = ax.bar(x, counts, color="#4c72b0", edgecolor="white", width=0.7)
    max_count = max(counts) if counts else 1
    for bar, count in zip(bars, counts):
        if count > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max_count * 0.02,
                str(count),
                ha="center",
                va="bottom",
                fontsize=BARS_ANNOT_FONTSIZE,
            )
    ax.set_xticks(x)
    ax.set_xticklabels([str(s) for s in sceneries], fontsize=BARS_TICK_FONTSIZE)
    ax.set_xlabel("Scenario", fontsize=BARS_LABEL_FONTSIZE)
    ax.tick_params(axis="y", labelsize=BARS_TICK_FONTSIZE)
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=3, integer=True))
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.margins(x=0.01)
    ax.set_ylim(top=max_count * BARS_YHEADROOM)  # folga p/ as anotacoes


def draw_boxplots(axes, df, sceneries):
    """Grade 2x3 de boxplots (mantem o visual anterior)."""
    for ax, var in zip(axes.flat, VARIABLES):
        data_by_scenery = [
            df[df["scenery"] == s][var].dropna().values for s in sceneries
        ]
        box = ax.boxplot(
            data_by_scenery,
            patch_artist=True,
            tick_labels=[str(s) for s in sceneries],
        )
        for b in box["boxes"]:
            b.set_facecolor("lightblue")
        for m in box["medians"]:
            m.set_color("red")
            m.set_linewidth(2)
        ax.set_title(prettify(var), fontweight="bold")
        ax.set_xlabel("Scenario")
        ax.set_ylabel("Value")
        if var == "jaccard_distance":
            ax.yaxis.set_major_formatter(
                ticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
            )
        ax.grid(True, alpha=0.3)


def load_activity(course, activity, number_to_name):
    """Carrega o total.csv e a contagem de padroes de um par (curso, atividade)."""
    csv_path = f"outputs/results/{course}/{activity}/total.csv"
    print(f"Lendo {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";")
    df = df[df["scenery"].isin(list(number_to_name))]

    sceneries = sorted(df["scenery"].unique())
    if len(sceneries) == 0:
        print(f"\nErro: nenhum cenario encontrado para {course}/{activity}.")
        sys.exit(1)
    print(f"Cenarios analisados: {sceneries}")

    counts = [
        count_patterns(pattern_path(SOURCE, course, activity, number_to_name[s]))
        for s in sceneries
    ]
    return df, sceneries, counts


def find_activities():
    """Lista os pares (curso, atividade) presentes em outputs/results."""
    results_dir = "outputs/results"
    pairs = []
    for course in sorted(os.listdir(results_dir)):
        course_dir = os.path.join(results_dir, course)
        if not course.isdigit() or not os.path.isdir(course_dir):
            continue
        for activity in sorted(os.listdir(course_dir)):
            if activity.isdigit() and os.path.isdir(os.path.join(course_dir, activity)):
                pairs.append((int(course), int(activity)))
    return pairs


def save_individual(course, activity, number_to_name):
    """Salva o par de arquivos separados (barras e grade) de uma atividade."""
    df, sceneries, counts = load_activity(course, activity, number_to_name)
    out_dir = f"outputs/figures/boxplots/{course}/{activity}"
    os.makedirs(out_dir, exist_ok=True)

    fig = plt.figure(figsize=(FIG_WIDTH, BARS_HEIGHT), layout="constrained")
    draw_bars(fig.subplots(), sceneries, counts)
    bars_file = os.path.join(out_dir, f"patterns_bars_{course}a{activity}.png")
    fig.savefig(bars_file, dpi=300, bbox_inches="tight")
    plt.close(fig)

    fig = plt.figure(figsize=(FIG_WIDTH, BOX_HEIGHT), layout="constrained")
    draw_boxplots(fig.subplots(2, 3), df, sceneries)
    box_file = os.path.join(out_dir, f"boxplots_grid_{course}a{activity}.png")
    fig.savefig(box_file, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Individuais salvos: {bars_file} e {box_file}")


def main():
    plt.rcParams["font.size"] = 10

    # Mapa numero-do-cenario -> nome (para achar o JSON de mineracao)
    number_to_name = {int(n.split("-")[0]): n for n in sceneries_names}

    total_height = len(PAIRS) * (BARS_HEIGHT + BOX_HEIGHT)
    fig = plt.figure(figsize=(FIG_WIDTH, total_height), layout="constrained")
    subfigs = fig.subfigures(
        2 * len(PAIRS), 1, height_ratios=[BARS_HEIGHT, BOX_HEIGHT] * len(PAIRS)
    )

    tags = iter("abcdefgh")
    for i, (course, activity) in enumerate(PAIRS):
        df, sceneries, counts = load_activity(course, activity, number_to_name)

        # Rotulo no topo esquerdo de cada painel (suptitle alinhado a esquerda):
        # o constrained layout reserva espaco pra ele, sem sobrepor os eixos,
        # e por ficar dentro da area do painel nao ha ambiguidade entre blocos.
        sf_bars = subfigs[2 * i]
        draw_bars(sf_bars.subplots(), sceneries, counts)
        sf_bars.suptitle(f"({next(tags)})", x=0.005, ha="left",
                         fontsize=TAG_FONTSIZE, fontweight="bold")

        sf_box = subfigs[2 * i + 1]
        draw_boxplots(sf_box.subplots(2, 3), df, sceneries)
        sf_box.suptitle(f"({next(tags)})", x=0.005, ha="left",
                        fontsize=TAG_FONTSIZE, fontweight="bold")

    out_dir = "outputs/figures/boxplots"
    os.makedirs(out_dir, exist_ok=True)
    parts = "_".join(f"{c}a{a}" for c, a in PAIRS)
    out_file = os.path.join(out_dir, f"patterns_boxplots_{parts}.png")
    fig.savefig(out_file, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Figura conjunta salva em: {out_file}")

    for course, activity in find_activities():
        save_individual(course, activity, number_to_name)


if __name__ == "__main__":
    main()
