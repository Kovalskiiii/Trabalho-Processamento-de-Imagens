# Dataset (não versionado)

**RodoSol-ALPR** (Laroca et al., VISAPP 2022), distribuído apenas para pesquisa acadêmica.
Obtenção: https://github.com/raysonlaroca/rodosol-alpr-dataset (acordo de licença enviado por e-mail institucional).
As imagens e anotações **não** são versionadas (ver `.gitignore`); só as listas de IDs abaixo são.

Estrutura esperada (mesma do dataset original, 5.000 imagens por pasta, 1280×720):

```text
dataset/
├── cars-br/          img_000001 … img_005000   (carros, placa padrão brasileiro)
├── cars-me/          img_010001 … img_015000   (carros, Mercosul)
├── motorcycles-br/   img_017501 … img_022500   (motos, padrão brasileiro)
└── motorcycles-me/   img_027501 … img_032500   (motos, Mercosul)
```

Cada `img_*.jpg` tem um `img_*.txt` com `type`, `plate`, `layout` e `corners` (4 cantos "x,y": sup-esq, sup-dir, inf-dir, inf-esq).

## Listas versionadas

| Arquivo | Imagens | Uso |
|---|---|---|
| `split.csv` | 26 (8 carros-br, 9 motos-br, 9 motos-me) | Exclusão: imagens usadas nas etapas anteriores do projeto, fora dos sorteios |
| `ajuste_m3.csv` | 200 (50 por pasta) | Ajuste dos parâmetros da M3 (semente 7; exclui `split.csv` e `amostra_m3.csv`) |
| `amostra_m3.csv` | 200 (50 por pasta) | **Teste final** da M3 (semente 2026; exclui `split.csv`) |

As três são disjuntas. Para montar as pastas de trabalho (links simbólicos) a partir delas, ver `src/amostra_m3.py` e o README principal. Ids que não estão em `split.csv` entram no conjunto de **avaliação** do `pipeline.py`.
