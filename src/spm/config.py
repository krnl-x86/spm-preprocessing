"""Configuracao legada.

Mantido apenas para os scripts ainda nao migrados (``scripts/mining.py``,
``scripts/viz/*``). A biblioteca recebe estes parametros por argumento; a matriz
de cenarios e importada de ``spm.sceneries``.
"""

from spm.sceneries import SCENERIES_NAMES  # noqa: F401  (re-export p/ scripts legados)
from spm.pipeline import resolve_total_sequences

COURSE = 2060
ACTIVITY = 2
USE_SPLIT = False
MINSUP = 0.08
# Derivado do mapa autoritativo em spm.pipeline.TOTAL_SEQUENCES para o par
# (COURSE, ACTIVITY) configurado, evitando divergência entre cursos/atividades.
TOTAL_SEQUENCES = resolve_total_sequences(COURSE, ACTIVITY)
