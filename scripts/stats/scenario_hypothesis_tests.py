"""Testes de hipotese entre cenarios para um par (COURSE, ACTIVITY).

Para cada variavel de interesse, compara as distribuicoes dos 24 cenarios do
``total.csv`` com uma bateria robusta, apropriada a dados desbalanceados (n de ~5
a ~8000 por cenario) e nao-normais (contagens de suporte assimetricas):

  Omnibus (ha diferenca entre cenarios?):
    * Levene / Brown-Forsythe  -> homogeneidade de variancia (pressuposto da ANOVA)
    * One-way ANOVA (F)        -> classico, assume variancias iguais
    * Welch's ANOVA (F*)       -> NAO assume variancias iguais (mais seguro aqui)
    * Kruskal-Wallis (H)       -> nao-parametrico, dispensa normalidade
  Tamanho de efeito (mais informativo que o p com N grande):
    * eta^2, omega^2 (ANOVA)  e  eta^2_H, epsilon^2 (Kruskal-Wallis)
  Pos-hoc par a par (quais cenarios diferem), com correcao de multiplas comparacoes:
    * Tamhane's T2   -> par com o lado parametrico (variancias/n desiguais)
    * Dunn (Holm)    -> par com o Kruskal-Wallis

Saidas em ``outputs/stats/{course}/{activity}/``:
    omnibus_{course}a{act}.csv            resumo por variavel
    {course}_activity{act}_posthoc.csv    TODOS os pares testaveis dos dois
                                          pos-hoc, em formato longo (variable;
                                          test;scenery_a;scenery_b;p_value;
                                          significant), com scenery_a < scenery_b.
                                          Pares que o teste nao conseguiu avaliar
                                          aparecem com p_value e significant
                                          vazios (ver pairs_from_matrix).

Com ``--legacy``, gera tambem o formato antigo (para comparacao):
    significant_pairs_{course}a{act}.csv  pares com p < alpha (ambos os pos-hoc)
    posthoc/tamhane_{var}.csv             matriz de p (Tamhane's T2)
    posthoc/dunn_{var}.csv                matriz de p (Dunn, Holm)

Uso:
    python scripts/stats/scenario_hypothesis_tests.py                 # usa spm.config
    python scripts/stats/scenario_hypothesis_tests.py -c 2065 -a 1
    python scripts/stats/scenario_hypothesis_tests.py --min-n 15      # ignora cenarios pequenos
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats
import scikit_posthocs as sp

sys.path.insert(0, "src")
from spm.config import COURSE as CFG_COURSE, ACTIVITY as CFG_ACTIVITY

# Mesmas 6 variaveis dos boxplots do artigo.
VARIABLES = [
    "sequence_size",
    "avg_time_span",
    "i_support",
    "s_support",
    "grade_avg",
    "jaccard_distance",
]


def cohen_label(eta2):
    """Rotulo qualitativo do tamanho de efeito (limiares de Cohen para eta^2)."""
    if np.isnan(eta2):
        return "na"
    if eta2 < 0.01:
        return "trivial"
    if eta2 < 0.06:
        return "pequeno"
    if eta2 < 0.14:
        return "medio"
    return "grande"


def anova_effect_sizes(groups):
    """eta^2 e omega^2 a partir das somas de quadrados entre/dentro dos grupos."""
    all_vals = np.concatenate(groups)
    n = all_vals.size
    k = len(groups)
    grand_mean = all_vals.mean()
    ss_between = sum(g.size * (g.mean() - grand_mean) ** 2 for g in groups)
    ss_total = ((all_vals - grand_mean) ** 2).sum()
    ss_within = ss_total - ss_between
    df_between = k - 1
    df_within = n - k
    if ss_total == 0 or df_within <= 0:
        return float("nan"), float("nan")
    ms_within = ss_within / df_within
    eta2 = ss_between / ss_total
    omega2 = (ss_between - df_between * ms_within) / (ss_total + ms_within)
    return eta2, omega2


def welch_anova(groups):
    """Welch's ANOVA (variancias desiguais). Ignora grupos com variancia zero."""
    usable = [g for g in groups if g.size >= 2 and g.var(ddof=1) > 0]
    k = len(usable)
    if k < 2:
        return float("nan"), float("nan"), float("nan"), k
    n_i = np.array([g.size for g in usable], dtype=float)
    mean_i = np.array([g.mean() for g in usable])
    var_i = np.array([g.var(ddof=1) for g in usable])
    w_i = n_i / var_i
    sum_w = w_i.sum()
    grand = (w_i * mean_i).sum() / sum_w
    num = (w_i * (mean_i - grand) ** 2).sum() / (k - 1)
    tmp = (((1 - w_i / sum_w) ** 2) / (n_i - 1)).sum()
    denom = 1 + (2 * (k - 2) / (k**2 - 1)) * tmp
    f_stat = num / denom
    df1 = k - 1
    df2 = (k**2 - 1) / (3 * tmp)
    p = stats.f.sf(f_stat, df1, df2)
    return f_stat, p, df2, k


def kruskal_effect_sizes(h, n, k):
    """Tamanho de efeito para Kruskal-Wallis: eta^2_H (0-1) e epsilon^2."""
    if n <= k:
        return float("nan"), float("nan")
    eta2_h = (h - k + 1) / (n - k)
    epsilon2 = h * (n + 1) / (n**2 - 1)
    return eta2_h, epsilon2


def pairs_from_matrix(matrix, var, test_name, alpha):
    """Extrai da matriz de p TODOS os pares testaveis, com scenery_a < scenery_b.

    Pares que o teste nao conseguiu avaliar saem com ``p_value`` e
    ``significant`` vazios, em vez de sumirem do arquivo: o caso tipico e o
    Tamhane's T2 entre dois cenarios de variancia zero (denominador 0/0), que
    ocorre quando todos os padroes de ambos tem o mesmo tamanho.
    """
    labels = sorted(matrix.columns)
    rows = []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            p = matrix.loc[a, b]
            evaluated = pd.notna(p)
            rows.append(
                {
                    "variable": var,
                    "test": test_name,
                    "scenery_a": a,
                    "scenery_b": b,
                    "p_value": round(float(p), 6) if evaluated else float("nan"),
                    "significant": bool(p < alpha) if evaluated else None,
                }
            )
    return rows


def undefined_pairs(labels, var, test_name):
    """Todos os pares com p indefinido, para quando o teste falha na variavel."""
    ordered = sorted(labels)
    return [
        {
            "variable": var,
            "test": test_name,
            "scenery_a": a,
            "scenery_b": b,
            "p_value": float("nan"),
            "significant": None,
        }
        for i, a in enumerate(ordered)
        for b in ordered[i + 1:]
    ]


def analyze_variable(df, var, sceneries, alpha, posthoc_dir, legacy=False):
    """Roda a bateria completa para uma variavel; devolve (resumo, pares_posthoc)."""
    groups, labels = [], []
    for s in sceneries:
        vals = df.loc[df["scenery"] == s, var].dropna().to_numpy(dtype=float)
        if vals.size >= 2:  # grupo precisa de >=2 obs para contribuir variancia
            groups.append(vals)
            labels.append(s)

    n = int(sum(g.size for g in groups))
    k = len(groups)
    summary = {
        "variable": var,
        "n": n,
        "k_sceneries": k,
        "n_min": int(min(g.size for g in groups)) if groups else 0,
        "n_max": int(max(g.size for g in groups)) if groups else 0,
    }

    if k < 2:
        print(f"  [aviso] '{var}': cenarios insuficientes (k={k}); pulando.")
        summary.update({c: float("nan") for c in (
            "levene_p", "anova_F", "anova_p", "welch_F", "welch_p",
            "kruskal_H", "kruskal_p", "eta2", "omega2", "eta2_H", "epsilon2")})
        summary["effect_label"] = "na"
        return summary, []

    # --- omnibus ---
    levene_stat, levene_p = stats.levene(*groups, center="median")  # Brown-Forsythe
    anova_F, anova_p = stats.f_oneway(*groups)
    welch_F, welch_p, _welch_df2, _welch_k = welch_anova(groups)
    kruskal_H, kruskal_p = stats.kruskal(*groups)

    # --- tamanho de efeito ---
    eta2, omega2 = anova_effect_sizes(groups)
    eta2_H, epsilon2 = kruskal_effect_sizes(kruskal_H, n, k)

    summary.update({
        "levene_p": round(levene_p, 6),
        "anova_F": round(anova_F, 4), "anova_p": round(anova_p, 6),
        "welch_F": round(welch_F, 4), "welch_p": round(welch_p, 6),
        "kruskal_H": round(kruskal_H, 4), "kruskal_p": round(kruskal_p, 6),
        "eta2": round(eta2, 4), "omega2": round(omega2, 4),
        "eta2_H": round(eta2_H, 4), "epsilon2": round(epsilon2, 4),
        "effect_label": cohen_label(eta2_H),
    })

    # --- pos-hoc (long format p/ scikit-posthocs) ---
    long_df = pd.concat(
        [pd.DataFrame({"scenery": lab, var: g}) for lab, g in zip(labels, groups)],
        ignore_index=True,
    )
    pairs = []
    if legacy:
        os.makedirs(posthoc_dir, exist_ok=True)

    try:
        # Tamhane's T2: pos-hoc parametrico para variancias/n desiguais (papel do
        # Games-Howell, ausente nesta versao do scikit-posthocs).
        t2 = sp.posthoc_tamhane(long_df, val_col=var, group_col="scenery")
        if legacy:
            t2.to_csv(os.path.join(posthoc_dir, f"tamhane_{var}.csv"), sep=";")
        pairs += pairs_from_matrix(t2, var, "tamhane_t2", alpha)
    except Exception as e:  # variancias/n minusculos podem quebrar o teste
        print(f"  [aviso] Tamhane T2 falhou p/ '{var}': {e}")
        pairs += undefined_pairs(labels, var, "tamhane_t2")

    try:
        dunn = sp.posthoc_dunn(long_df, val_col=var, group_col="scenery", p_adjust="holm")
        if legacy:
            dunn.to_csv(os.path.join(posthoc_dir, f"dunn_{var}.csv"), sep=";")
        pairs += pairs_from_matrix(dunn, var, "dunn_holm", alpha)
    except Exception as e:
        print(f"  [aviso] Dunn falhou p/ '{var}': {e}")
        pairs += undefined_pairs(labels, var, "dunn_holm")

    return summary, pairs


def run_tests(course, activity, min_n=2, alpha=0.05, legacy=False):
    """Roda a bateria completa para (course, activity) e salva os artefatos.

    Ponto de entrada programatico (usado pelo CLI e pelo notebook). Devolve
    ``(omnibus_df, posthoc_df)`` alem de gravar os CSVs em ``outputs/stats/``.
    Com ``legacy=True`` grava tambem o formato antigo (matrizes de p e
    significant_pairs) para comparacao.
    """
    csv_path = f"outputs/results/{course}/{activity}/total.csv"
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"{csv_path} nao encontrado. Rode o pipeline dessa atividade antes."
        )

    print(f"Lendo {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";")
    df["scenery"] = pd.to_numeric(df["scenery"], errors="coerce").astype("Int64")

    # aplica min-n: cenarios com poucas observacoes sao descartados (e reportados)
    counts = df.groupby("scenery").size()
    kept = sorted(int(s) for s, c in counts.items() if c >= min_n)
    dropped = sorted(int(s) for s, c in counts.items() if c < min_n)
    if dropped:
        print(f"Cenarios ignorados (n < {min_n}): {dropped}")
    small = sorted(int(s) for s, c in counts.items() if s in kept and c < 15)
    if small:
        print(f"[atencao] cenarios com n pequeno (<15), baixa potencia: {small}")
    print(f"Cenarios analisados ({len(kept)}): {kept}")

    out_dir = f"outputs/stats/{course}/{activity}"
    posthoc_dir = os.path.join(out_dir, "posthoc")
    os.makedirs(out_dir, exist_ok=True)

    summaries, all_pairs = [], []
    for var in VARIABLES:
        if var not in df.columns:
            print(f"  [aviso] coluna '{var}' ausente; pulando.")
            continue
        print(f"\n== {var} ==")
        summary, pairs = analyze_variable(df, var, kept, alpha, posthoc_dir,
                                          legacy=legacy)
        summaries.append(summary)
        all_pairs.extend(pairs)
        n_sig = sum(1 for p in pairs if p["significant"])
        print(f"  ANOVA p={summary['anova_p']}  Welch p={summary['welch_p']}  "
              f"Kruskal p={summary['kruskal_p']}  eta2_H={summary['eta2_H']} "
              f"({summary['effect_label']})  pares signif.={n_sig}/{len(pairs)}")

    omnibus_df = pd.DataFrame(summaries)
    omnibus_file = os.path.join(out_dir, f"omnibus_{course}a{activity}.csv")
    omnibus_df.to_csv(omnibus_file, sep=";", index=False)

    posthoc_df = pd.DataFrame(all_pairs)
    posthoc_file = os.path.join(out_dir, f"{course}_activity{activity}_posthoc.csv")
    posthoc_df.to_csv(posthoc_file, sep=";", index=False)

    print("\n" + "=" * 70)
    print(omnibus_df.to_string(index=False))
    print("=" * 70)
    n_sig = sum(1 for p in all_pairs if p["significant"])
    n_undef = sum(1 for p in all_pairs if p["significant"] is None)
    print(f"\nResumo omnibus:   {omnibus_file}")
    print(f"Pares pos-hoc:    {posthoc_file}  ({len(all_pairs)} linhas, "
          f"{n_sig} significativos, {n_undef} sem p definido)")

    if legacy:
        sig_df = posthoc_df[posthoc_df["significant"].eq(True)].drop(columns=["significant"])
        sig_file = os.path.join(out_dir, f"significant_pairs_{course}a{activity}.csv")
        sig_df.to_csv(sig_file, sep=";", index=False)
        print(f"[legacy] Pares significativos: {sig_file}  ({len(sig_df)} linhas)")
        print(f"[legacy] Matrizes pos-hoc:  {posthoc_dir}/")

    return omnibus_df, posthoc_df


def main():
    parser = argparse.ArgumentParser(description="Testes de hipotese entre cenarios.")
    parser.add_argument("-c", "--course", type=int, default=CFG_COURSE)
    parser.add_argument("-a", "--activity", type=int, default=CFG_ACTIVITY)
    parser.add_argument("--min-n", type=int, default=2,
                        help="n minimo por cenario para entrar na analise (default: 2)")
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--legacy", action="store_true",
                        help="gera tambem o formato antigo (matrizes de p e "
                             "significant_pairs) para comparacao")
    args = parser.parse_args()

    try:
        run_tests(args.course, args.activity, min_n=args.min_n, alpha=args.alpha,
                  legacy=args.legacy)
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
