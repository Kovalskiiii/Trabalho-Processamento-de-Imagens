# ALPR didático — Projeto Aplicado Longitudinal (PDI)

**Problema:** localizar a placa de um veículo em uma foto de pedágio e segmentar/reconhecer seus caracteres (ALPR clássico, sem treinamento).  
**Entrada → saída:** imagem 1280×720 (carro ou moto) → caixa da placa, 4 cantos, placa retificada, componentes de caracteres e texto lido.  
**Etapa:** M3 final — cadeia completa (localizar → cantos estimados → retificar → segmentar → OCR), avaliada num teste independente de 200 imagens.  
**Integrantes:** José Vitor da Rosa (`j0se-R`), Kauã Kovalski de Campos (`Kovalskiiii`), Emanuel Muller Bueno (`Emanuel-Muller`).  
**Tecnologias:** Python 3.10+ (testado 3.14), OpenCV 5.1, numpy, Tesseract 5 (pytesseract). *Mudança em relação à M1:* a proposta previa C++; o grupo passou para Python por facilidade de desenvolvimento (a API do OpenCV é equivalente).  
**Relatórios:** [`docs/relatorio_final.md`](docs/relatorio_final.md) (final) · [`docs/proposta.md`](docs/proposta.md) (proposta inicial).  
**Vídeo da apresentação (M3-B):** **[link do YouTube, não listado — a preencher]**

## Estágio atual

Cadeia executável de ponta a ponta, com métrica própria por etapa. Resultados no **teste** (200 imagens sorteadas, 50 por categoria, nunca usadas para ajuste; `results/m3_teste/`, `results/m3_teste_exp/`):

| Etapa | Método final | Baseline | **Final** |
|---|---|---:|---:|
| Localização (IoU ≥ 0,5) | Sobel + morfologia, escalas 2×/1×, candidatos ranqueados pela segmentação (detector D) | 63/200 | **113/200** (precisão = revocação = 0,57) |
| Cantos | Caixa + prior de proporção 40:13 | — | 6,5 px (carros) · 17,7 px (motos) |
| Caracteres (7; motos 3+4) | CLAHE + limiar adaptativo + componentes | 30/200 | **91/200** |
| Placa lida inteira | Tesseract por linha + correção de formato | 6/200 | **23/200** |

Por categoria (placa lida, cadeia automática): carros BR 18/50, carros Mercosul 5/50, motos 0/100. Gargalos: cantos das motos e fonte Mercosul no OCR. Detalhes, ablações e análise de erros no [relatório final](docs/relatorio_final.md).

## Dados

[RodoSol-ALPR](https://github.com/raysonlaroca/rodosol-alpr-dataset) completo (20.000 imagens, 4 pastas de 5.000), uso acadêmico mediante acordo de licença. **As imagens não são versionadas**; veja em [`dataset/README.md`](dataset/README.md) como obtê-las. Versionadas ficam só as listas de IDs:

| Lista | Imagens | Uso |
|---|---|---|
| `dataset/split.csv` | 26 | Exclusão: imagens usadas nas etapas anteriores, fora dos sorteios |
| `dataset/ajuste_m3.csv` | 200 | Ajuste dos parâmetros da M3 (semente 7) |
| `dataset/amostra_m3.csv` | 200 | **Teste final** (semente 2026) |

## Instalação

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate   |   Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

OCR: instale também o binário **Tesseract** (Arch: `sudo pacman -S tesseract tesseract-data-eng`; Ubuntu: `sudo apt install tesseract-ocr`; Windows: instalador UB-Mannheim e adicionar ao PATH). Sem ele o pipeline roda, mas `texto_lido` fica vazio.

## Execução reproduzível

Com o dataset em `dataset/<pasta>/img_*.jpg` (+ `.txt`), monte as pastas de trabalho (links simbólicos a partir das listas):

```bash
python src/amostra_m3.py                                                          # teste  -> dataset_m3/
python src/amostra_m3.py --semente 7 --excluir dataset/amostra_m3.csv \
       --saida-lista dataset/ajuste_m3.csv --pasta-links dataset_ajuste_m3        # ajuste -> dataset_ajuste_m3/
```

Depois:

```bash
python -m unittest discover -s tests -v                                                    # 14 verificações
python src/pipeline.py     --dataset dataset_m3 --output results/m3_teste --split-file dataset/split.csv
python src/experimentos.py --dataset dataset_m3 --output results/m3_teste_exp --split-file dataset/split.csv
python src/experimentos.py --dataset dataset_ajuste_m3 --output results/m3_ajuste --split-file dataset/split.csv
python src/make_figures.py --results results/m3_teste --out docs/figs
```

**Não use `--dataset dataset`**: processaria as 20.000 imagens (horas). Opcional: `--corner-method caixa|minarearect` no `pipeline.py`.

**Exemplo mínimo:** para `img_000029` (carro, em `dataset_m3/cars-br/`), `results/m3_teste/cadeia/img_000029/automatica/` traz `01_cantos.jpg` (verde: anotados; vermelho: estimados), `02_retificada.png` e `03_componentes.png`; `results/m3_teste/quadro_por_imagem.csv` registra `localizada=1`, `n_componentes=7` e `texto_lido=OYX4758` (correto).

A coluna `escura` marca cenas com brilho médio < 65 (heurística para "noturnas").

## Estrutura

```text
.
├── README.md  requirements.txt  .gitignore
├── dataset/       # README + listas versionadas (split.csv, ajuste_m3.csv, amostra_m3.csv); imagens não versionadas
├── docs/          # proposta.md, relatorio_final.md, figs/
├── src/           # pipeline.py, experimentos.py, amostra_m3.py, make_figures.py
├── tests/         # test_pipeline.py
└── results/
    ├── m3_teste/          # pipeline final no teste (CSVs; imagens geradas ficam fora do Git)
    ├── m3_teste_exp/      # baseline e ablações no teste (tabela_consolidada.md)
    └── m3_ajuste/         # baseline e ablações no ajuste
```

Fora do Git (`.gitignore`): as imagens do dataset, as pastas de links (`dataset_m3/`, `dataset_ajuste_m3/`) e as imagens geradas em `results/*/deteccao|segmentacao|cadeia/`, que mostram placas reais e são recriadas pelo `pipeline.py`.

## Contribuições

A preencher pelo grupo, com evidências (tabela na seção 11 do relatório final).

## Uso de IA generativa (a preencher pelo grupo)

| Ferramenta | Finalidade | Materiais modificados ou gerados | Link da conversa | Como foi verificado |

foi utilizado o Claude (Anthropic), na criação da estrutura de pastas do projeto e para redigir o documento "README.md". 

*Se não houve uso de IA generativa, registrar aqui: __________.*

## Referências

- Laroca, R. et al. “On the Cross-dataset Generalization in License Plate Recognition.” VISAPP, 2022.
- RodoSol-ALPR: https://github.com/raysonlaroca/rodosol-alpr-dataset
- OpenCV: https://docs.opencv.org/ · Tesseract OCR: https://github.com/tesseract-ocr/tesseract
