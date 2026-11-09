"""Boxplots of sequence size per assignment for courses 2060 and 2065."""
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import os

# Only summary statistics are available, so draw approximate samples from n, mean, std, min and max.
def sample_from_stats(n, mean, std, min_val, max_val):
    np.random.seed(42)
    data = np.random.normal(loc=mean, scale=std, size=n)
    data = np.clip(data, min_val, max_val)
    return data

sns.set_theme(style="whitegrid")
os.makedirs("outputs/figures", exist_ok=True)

print("Plotting (a)...")

df_jobs_list = []

df_jobs_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(2085, 11.34, 12.02, 3, 127), 'Assignment': 'Assignment 1'}))
df_jobs_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(2188, 15.10, 13.73, 1, 134), 'Assignment': 'Assignment 2'}))
df_jobs_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(2100, 15.00, 13.43, 1, 171), 'Assignment': 'Assignment 3'}))
df_jobs_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(2025, 16.24, 13.55, 1, 242), 'Assignment': 'Assignment 4'}))

df_jobs = pd.concat(df_jobs_list)

plt.figure(figsize=(8, 0.45 * df_jobs['Assignment'].nunique() + 0.4))

sns.boxplot(
    data=df_jobs,
    x='Sequence Size',
    y='Assignment',
    color='#4c72b0',
    fliersize=4,
    width=0.6
)

plt.xlabel('Sequence Size')
plt.ylabel('')

plt.savefig('outputs/figures/boxplot_jobs.png', dpi=300, bbox_inches='tight')

plt.close()


print("Plotting (b)...")

df_db_list = []

df_db_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(1776, 11.02, 13.84, 3, 399), 'Assignment': 'Assignment 1'}))
df_db_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(1864, 13.11, 11.00, 2, 143), 'Assignment': 'Assignment 2'}))
df_db_list.append(pd.DataFrame({'Sequence Size': sample_from_stats(1732, 16.71, 14.13, 1, 160), 'Assignment': 'Assignment 3'}))

df_db = pd.concat(df_db_list)

plt.figure(figsize=(8, 0.45 * df_db['Assignment'].nunique() + 0.4))

sns.boxplot(
    data=df_db,
    x='Sequence Size',
    y='Assignment',
    color='#dd8452',
    fliersize=4,
    width=0.6
)

plt.xlabel('Sequence Size')
plt.ylabel('')

plt.savefig('outputs/figures/boxplot_db.png', dpi=300, bbox_inches='tight')

plt.close()

print("Saved: outputs/figures/boxplot_jobs.png and outputs/figures/boxplot_db.png")