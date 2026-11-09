"""Agrega o material suplementar do artigo em ``outputs/supplementary``.

Reune, num diretorio unico pronto para submissao:

  csv/      -> os 3 CSVs consolidados (general_info, top_k, total) de
               ``outputs/results/merged`` (gerados pelo merge_results.py)
  figures/  -> histograma de padroes por cenario e grade de boxplots de cada
               curso/atividade, renomeados para ``{curso}_activity{n}_...``
  stats/    -> testes de hipotese por curso/atividade: omnibus e o CSV
               longo consolidado dos pos-hoc (Tamhane e Dunn)
  notebook/ -> versao HTML do notebook que documenta e valida o metodo

Roda depois de ``merge_results.py``, ``combined_patterns_boxplots.py`` e
``stats/scenario_hypothesis_tests.py``; avisa (sem falhar) sobre o que nao
encontrar.
"""

import os
import shutil
import sys

RESULTS_DIR = "outputs/results"
MERGED_DIR = os.path.join(RESULTS_DIR, "merged")
FIGURES_DIR = "outputs/figures/boxplots"
STATS_DIR = "outputs/stats"
NOTEBOOK_HTML = "notebooks/scenario_hypothesis_tests.html"
OUT_DIR = "outputs/supplementary"

MERGED_FILES = ["general_info.csv", "top_k.csv", "total.csv"]


def find_activities():
    """Lista os pares (curso, atividade) presentes em outputs/results."""
    pairs = []
    for course in sorted(os.listdir(RESULTS_DIR)):
        course_dir = os.path.join(RESULTS_DIR, course)
        if not course.isdigit() or not os.path.isdir(course_dir):
            continue
        for activity in sorted(os.listdir(course_dir)):
            if activity.isdigit() and os.path.isdir(os.path.join(course_dir, activity)):
                pairs.append((int(course), int(activity)))
    return pairs


def copy(src, dst, missing):
    """Copia src -> dst, criando o destino; registra ausencias em missing."""
    if not os.path.exists(src):
        missing.append(src)
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    print(f"  {src} -> {dst}")
    return True


def main():
    pairs = find_activities()
    if not pairs:
        print(f"Erro: nenhum par curso/atividade encontrado em {RESULTS_DIR}.")
        sys.exit(1)

    missing = []

    print("== CSVs consolidados ==")
    for filename in MERGED_FILES:
        copy(os.path.join(MERGED_DIR, filename),
             os.path.join(OUT_DIR, "csv", filename), missing)

    print("== Figuras por curso/atividade ==")
    for course, activity in pairs:
        fig_dir = os.path.join(FIGURES_DIR, str(course), str(activity))
        prefix = f"{course}_activity{activity}"
        copy(os.path.join(fig_dir, f"patterns_bars_{course}a{activity}.png"),
             os.path.join(OUT_DIR, "figures", f"{prefix}_patterns_histogram.png"),
             missing)
        copy(os.path.join(fig_dir, f"boxplots_grid_{course}a{activity}.png"),
             os.path.join(OUT_DIR, "figures", f"{prefix}_metrics_boxplots.png"),
             missing)

    print("== Testes de hipotese ==")
    for course, activity in pairs:
        src_dir = os.path.join(STATS_DIR, str(course), str(activity))
        dst_dir = os.path.join(OUT_DIR, "stats", f"{course}_activity{activity}")
        copy(os.path.join(src_dir, f"omnibus_{course}a{activity}.csv"),
             os.path.join(dst_dir, "omnibus.csv"), missing)
        copy(os.path.join(src_dir, f"{course}_activity{activity}_posthoc.csv"),
             os.path.join(dst_dir, "posthoc.csv"), missing)

    print("== Notebook ==")
    copy(NOTEBOOK_HTML,
         os.path.join(OUT_DIR, "notebook", os.path.basename(NOTEBOOK_HTML)),
         missing)

    if missing:
        print("\n[aviso] itens nao encontrados (gere-os e rode de novo):")
        for path in missing:
            print(f"  - {path}")
    total = sum(len(files) for _, _, files in os.walk(OUT_DIR))
    print(f"\nMaterial suplementar em {OUT_DIR}: {total} arquivos.")


if __name__ == "__main__":
    main()
