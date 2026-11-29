# Relatório final — ALPR didático (M3)

Projeto Aplicado Longitudinal · Processamento de Imagens 2026-02 · Grupo 07
Integrantes: José Vitor da Rosa, Kauã Kovalski de Campos, Emanuel Muller Bueno.
Repositório: https://github.com/Kovalskiiii/Trabalho-Processamento-de-Imagens · Commit/tag da versão final: **[a preencher]**

> Todos os números deste relatório vêm de `results/m3_teste/*.csv` (pipeline final), `results/m3_teste_exp/tabela_consolidada.md` (baseline e ablações no teste) e `results/m3_ajuste/` (mesmos experimentos na amostra de ajuste), gerados pelos comandos da seção 12. Versões usadas: Python 3.14.6, OpenCV 5.1.0, numpy 2.5.5, pytesseract 0.3.13, Tesseract 5.5.3. Versões anteriores do projeto: histórico do Git.

## 1. Problema, contexto, objetivos e escopo final

**Problema.** Dada uma foto de cena de pedágio (1280×720) com um carro ou uma moto, localizar a placa, retificá-la, separar os caracteres e ler o texto (ALPR clássico, sem treinamento).

**Escopo final concluído.** Cadeia única e executável: *localizar placa → estimar cantos → retificar → segmentar caracteres → OCR (Tesseract)*, com métrica própria por etapa e comparação com a cadeia "oráculo" (cantos anotados). Fora do escopo: vídeo, rastreamento, treinamento de modelos, placas fora do padrão brasileiro/Mercosul.

**Saída verificável.** Para cada imagem: caixa da placa, quatro cantos estimados, placa retificada, componentes de caracteres e texto lido (`results/m3_teste/quadro_por_imagem.csv`, `results/m3_teste/cadeia/<id>/`).

**Critérios de sucesso (teste independente, 200 imagens).**

| Critério | Resultado | Atendido? |
|---|---|---|
| Localizar a placa (IoU ≥ 0,5) | 113/200 (carros 61/100; motos 52/100); precisão = revocação = 0,57 | Parcial |
| Separar 7 caracteres (3+4 em motos) | 91/200 na cadeia automática (133/200 com cantos anotados) | Parcial |
| Ler a placa inteira corretamente | 23/200 (carros 23/100; motos 0/100) | Parcial nos carros; não atendido nas motos |

## 2. Fundamentação e fontes

- Detecção por bordas verticais (Sobel) + fechamento morfológico + filtro geométrico de contornos: abordagem clássica de ALPR; a placa tem alta densidade de bordas verticais pelos caracteres.
- CLAHE, limiarização global (fixa, Otsu) e adaptativa, abertura morfológica e rotulagem de componentes conexos (OpenCV).
- Retificação por homografia (`getPerspectiveTransform`) e OCR com Tesseract (modo de linha única, lista de caracteres A-Z0-9).
- Formato das placas brasileiras: 3 letras + 1 dígito + letra (Mercosul) ou dígito (padrão antigo) + 2 dígitos; usado na correção posicional do OCR.
- Dataset: Laroca, R. et al., *On the Cross-dataset Generalization in License Plate Recognition*, VISAPP 2022 (RodoSol-ALPR). OpenCV e Tesseract: referências na seção 12.

## 3. Dados, referências e protocolo de avaliação

- **Origem e licença:** RodoSol-ALPR completo (20.000 imagens: 5.000 por pasta `cars-br`, `cars-me`, `motorcycles-br`, `motorcycles-me`), obtido mediante acordo de licença, uso acadêmico. Imagens e anotações **não** são versionadas (`.gitignore`, `dataset/README.md`); as listas de IDs usadas são versionadas.
- **Referência:** anotação do próprio dataset (tipo, texto da placa, layout e 4 cantos). Não há caixas de caracteres anotadas.
- **Três conjuntos disjuntos** (estratificados: 50 imagens por pasta, sorteio com semente fixa, `src/amostra_m3.py`):

| Conjunto | Lista versionada | Imagens | Uso |
|---|---|---|---|
| Exclusão | `dataset/split.csv` | 26 | Imagens usadas nas etapas anteriores para escolher o detector C, o prior de cantos e a segmentação; excluídas dos sorteios |
| Ajuste M3 | `dataset/ajuste_m3.csv` (semente 7) | 200 | **Única** base para escolher os parâmetros novos da M3 |
| **Teste M3** | `dataset/amostra_m3.csv` (semente 2026) | **200** | Avaliação final, executada **uma vez** com tudo congelado |

- **Ordem do protocolo.** (1) O teste foi sorteado primeiro e rodado uma vez com a versão anterior do código (detector C, OCR da placa inteira), o que serviu de diagnóstico e mostrou os gargalos (detector e OCR); (2) a amostra de ajuste foi sorteada depois, sem sobreposição; (3) todas as escolhas novas (filtros e ranqueamento do detector D, recortes e fallback do OCR, confirmação do método de cantos) foram feitas só no ajuste (`results/m3_ajuste/`); (4) o teste foi rodado de novo, uma única vez, com os parâmetros congelados. **Ressalva:** o diagnóstico inicial (passo 1) olhou para o teste e orientou *quais* etapas melhorar, mas nenhum parâmetro foi escolhido com base nele.
- **Condições no teste:** 24 de 200 cenas escuras (brilho médio < 65, heurística); carros e motos, placas brasileiras e Mercosul em igual número (a proporção natural do dataset não é preservada).
- **Métricas por etapa:**
  - *Placa encontrada:* o sistema emite a caixa top-1 (ou nada). Correspondência: verdadeiro positivo se IoU(caixa top-1, caixa envolvente dos cantos anotados) ≥ 0,5; falso positivo se emitiu com IoU < 0,5; falso negativo se a placa não foi casada. Precisão = VP / emitidas; revocação = VP / imagens (`precisao_revocacao_deteccao.csv`).
  - *Cantos:* erro médio (px) entre os 4 cantos estimados e anotados, nas placas localizadas.
  - *Caracteres separados:* `estrutura_ok` = 7 componentes (motos: 3 na linha de cima e 4 na de baixo). **É um proxy:** não prova que cada componente é um caractere.
  - *Texto lido:* placa inteira correta e distância de Levenshtein contra o texto anotado.
- **Caráter da avaliação:** com o dataset completo foi possível separar ajuste e teste; a avaliação final **é independente** dos ajustes de parâmetros, com a ressalva do diagnóstico inicial acima. Ajuste e teste vêm das mesmas câmeras e da mesma distribuição, então o resultado não indica desempenho em outras câmeras.

## 4. Pipeline final e organização

1. **Entrada:** pasta com subpastas `img_*.jpg` + `.txt` (`dataset_m3/` contém links para as 200 imagens do teste).
2. **Pré-processamento e detecção (`detect_candidates`, `detect`, config D):** para as escalas 2× e 1×: bilateral → Sobel em x → Otsu → fechamento 25×5 → abertura 5×3 → contornos → filtro (área ≥ 300, preenchimento > 0,3, proporção 1,0–7,0) → até 15 candidatos por escala.
3. **Representação/descrição e decisão do candidato (`candidate_score`):** cada candidato é retificado e segmentado; seus componentes são descritos (contagem, alturas, posição por linha). Pontuação = −|n − 7| − [CV das alturas > 0,2] + [estrutura 7 ou 3+4 confere]. Vence o maior escore; empate mantém a ordem por área.
4. **Cantos (`estimate_corners`, `caixa_proporcao`):** caixa vencedora estendida para cima até a proporção 40:13 (placas de 1 linha), mantendo a base.
5. **Retificação (`rectify`):** homografia para 300×100 px (1 linha) ou 200×170 px (2 linhas), decidido pela proporção dos cantos estimados (não pelo tipo anotado).
6. **Segmentação (`segment`, adaptativa):** cinza → CLAHE 4×4 → Gaussiano 3×3 → limiar adaptativo gaussiano (janela 31, C=10) → abertura 2×2 → componentes conexos → filtro de caractere (altura 22–95% da placa, largura ≤ altura, sem tocar a borda). Descritores por componente em `descritores_componentes.csv`.
7. **Reconhecimento (`read_plate`, `linhas_formato`):** placa de 1 linha recortada de 15% a 97% da altura (remove a faixa BRASIL/município); placa de 2 linhas lida em duas faixas (25–58% e 58–97%). Tesseract `--psm 7`, A-Z0-9, Otsu; correção posicional (`fix_format`: 0→O, 1→I, 8→B… nas posições de letra e o inverso nas de dígito; a 5ª posição fica como lida). Se o resultado não casa com o formato da placa, repete com limiar adaptativo.

**Organização:** `src/pipeline.py` (cadeia e experimentos E1–E3), `src/experimentos.py` (baseline e ablações), `src/amostra_m3.py` (sorteios e links), `src/make_figures.py`, `tests/test_pipeline.py`, `dataset/*.csv`, `results/`, `docs/`. As imagens intermediárias (`results/*/deteccao|segmentacao|cadeia/`) não são versionadas por mostrarem placas reais; são recriadas pelo `pipeline.py`.

## 5. Justificativa das decisões e parâmetros

| Decisão | Problema que resolve | Evidência |
|---|---|---|
| Ampliação 2× antes do detector | Placas de moto pequenas não viram um bloco no fechamento 25×5 | Teste, A1: 63 → 81 de 200 |
| **Ranqueamento pela segmentação (novo)** | O maior contorno costuma ser grade, logo ou janela, não a placa | Teste, A1b: C 81 → 97 |
| **Filtros afrouxados + escala 1× (novo)** | Placas rejeitadas por pouco (proporção > 5,5, preenchimento < 0,5) ou fundidas a outras bordas | Só ajuda com ranqueamento: 53 sem, 113 com (A1b) |
| Prior de proporção nos cantos | A caixa detectada corta a faixa superior das placas | Teste, A2: 13,1 → 11,7 px; confirmado no ajuste (14,0 → 12,9) |
| Limiar adaptativo | Iluminação irregular e caracteres pequenos | Teste, 7.1: erro de contagem 2,77 / 1,46 → 0,64 |
| **OCR por linha + correção de formato (novo)** | Tesseract lia a faixa superior, trocava letra/dígito e não lia as 2 linhas da moto | Ajuste (cantos anotados): 18 → 58 de 200; teste, A3: 7 → 15 |
| Tamanho da retificação pela proporção | Em cadeia real o tipo do veículo não é conhecido | Mesma regra no oráculo e na automática |

**Parâmetros novos e como foram escolhidos (só no ajuste, `results/m3_ajuste/`).**

| Parâmetro | Valores testados | Escolhido | Localização / leitura no ajuste |
|---|---|---|---|
| Ordenação dos candidatos | área × segmentação | segmentação | 84 → 99 de 200 |
| Preenchimento mínimo | 0,5 / 0,4 / 0,3 / 0,2 | 0,3 | 121 / 129 / 128 (0,4 / 0,3 / 0,2) |
| Proporção máxima | 5,5 / 7 / 8 | 7 | 8 não mudou nada sobre 7 |
| Escalas | 2× / 2×+1× / 2×+1×+3× | 2×+1× | 3× ganhou só 1 imagem (130 contra 129), com mais tempo |
| Candidatos por escala | 5 / 10 / 15 / 25 | 15 | 25 não mudou nada |
| Recorte do topo, placa de 1 linha | 0 / 0,15 / 0,25 / 0,3 | 0,15 | 44 / 58 / 53 / 53 placas lidas (cantos anotados) |
| Divisão das 2 linhas da moto (topo / corte) | (0,05/0,42) … (0,25/0,58) | 0,25 / 0,58 | Motos BR lidas: 0 → 15 de 50 |
| Fallback com limiar adaptativo | sim / não | sim | 47 → 53 de 200 |

Os números da varredura vêm da bancada de ajuste; a configuração final no ajuste está em `results/m3_ajuste/tabela_consolidada.md` (D: 132/200 localizadas).

**Mudanças em relação à proposta (M1).** (i) **Haar Cascade não foi implementada:** a cascade prevista (`haarcascade_russian_plate_number.xml`) é treinada para placas russas e não vem no pacote `opencv-python` 5.1; o grupo preferiu comparar variantes do detector por contornos (A, C, D), o que responde a pergunta "qual detector generaliza melhor" com ablação controlada. (ii) **O OCR lê linhas recortadas, não caracteres isolados:** a segmentação por componentes é usada para escolher a placa (ranqueamento) e para medir a estrutura, mas o Tesseract tem desempenho melhor com a linha inteira do que com caracteres isolados de poucos pixels. (iii) Equalização global de histograma substituída por CLAHE (local). (iv) Linguagem C++ → Python.

## 6. Baseline, comparação e procedimento experimental

- **Baseline (configuração inicial):** detector A (escala 1×, área mínima 600) + cantos pela caixa + limiar fixo + OCR da placa inteira.
- **Intermediária:** detector C (2×, área 300) + cantos com prior de proporção + limiar adaptativo + OCR da placa inteira.
- **Final:** detector D + cantos com prior + adaptativo + OCR por linha com correção de formato.
- **Mesmas 200 imagens, mesmas referências e métricas** em todas as comparações (`python src/experimentos.py --dataset dataset_m3 ...`). Os mesmos experimentos no ajuste estão em `results/m3_ajuste/`.
- **7.1:** limiar fixo × Otsu × adaptativo sobre placas retificadas pelos cantos anotados.
- **A1:** ablação fatorial 2×2 do detector (ampliação × área mínima).
- **A1b:** ablação fatorial 2×2 do detector (filtros afrouxados + escalas × ranqueamento).
- **A2:** método de cantos (caixa, caixa+proporção, `minAreaRect`) sobre as localizadas de D.
- **A3:** cadeia ponta a ponta, **adicionando uma mudança por vez** ao baseline e **removendo uma por vez** das versões finais.
- **Oráculo × automática:** mostra quanto os cantos anotados inflam os resultados.

## 7. Resultados (teste, 200 imagens)

### 7.1 Segmentação: limiar fixo × Otsu × adaptativo (cantos anotados; `resumo_segmentacao_*.csv`)

| Config | Erro abs. médio (200) | Estrutura OK (200) | Carros: erro médio | Motos: erro médio | Motos: estrutura OK |
|---|---:|---:|---:|---:|---:|
| Fixo (120) | 2,77 | 73/200 | 2,30 | 3,24 | 24/100 |
| Otsu | 1,46 | 113/200 | 0,89 | 2,03 | 36/100 |
| **Adaptativo** | **0,64** | **133/200** | **0,42** | **0,86** | **60/100** |

O limiar adaptativo, escolhido antes deste teste, continua o melhor no teste independente, para carros e motos.

### 7.2 Baseline e ablações (`results/m3_teste_exp/tabela_consolidada.md`)

**A1 — Detecção (ampliação × área mínima): localização (IoU ≥ 0,5)**

| Config | Localizada | Carros | Motos | IoU médio |
|---|---:|---:|---:|---:|
| A_baseline (esc 1,0, área 600) | 63/200 | 38/100 | 25/100 | 0,23 |
| só ampliação (esc 2,0, área 600) | 81/200 | 43/100 | 38/100 | 0,30 |
| só área (esc 1,0, área 300) | 63/200 | 38/100 | 25/100 | 0,23 |
| C (esc 2,0, área 300) | 81/200 | 43/100 | 38/100 | 0,30 |

**A1b — Detecção (filtros/escalas × ranqueamento)**

| Config | Localizada | Carros | Motos | IoU médio |
|---|---:|---:|---:|---:|
| C (sem nenhuma das duas) | 81/200 | 43/100 | 38/100 | 0,30 |
| C + ranqueamento | 97/200 | 59/100 | 38/100 | 0,35 |
| D sem ranqueamento | 53/200 | 17/100 | 36/100 | 0,23 |
| **D (ambas)** | **113/200** | **61/100** | **52/100** | **0,46** |

**Precisão e revocação da detecção** (`precisao_revocacao_deteccao.csv`)

| Detector | Emitidas | VP | FP | FN | Precisão | Revocação |
|---|---:|---:|---:|---:|---:|---:|
| A | 149 | 63 | 86 | 137 | 0,42 | 0,32 |
| C | 198 | 81 | 117 | 119 | 0,41 | 0,41 |
| **D** | 200 | 113 | 87 | 87 | **0,57** | **0,57** |

D por pasta: cars-br 32/50, cars-me 29/50, motorcycles-br 26/50, motorcycles-me 26/50. Como D sempre emite uma caixa, precisão e revocação coincidem.

**A2 — Cantos: erro médio (px) nas 113 localizadas de D**

| Método | Erro médio |
|---|---:|
| caixa | 13,1 |
| **caixa_proporcao** | **11,7** |
| minAreaRect | 21,6 |

**A3 — Cadeia ponta a ponta**

| Variante | Localizada | Estrutura OK | Placa correta | Erro char médio |
|---|---:|---:|---:|---:|
| baseline | 63 | 30 | 6 | 6,43 |
| +detector_C | 81 | 33 | 4 | 7,42 |
| +cantos_proporcao | 63 | 37 | 8 | 6,40 |
| +segmentacao_adaptativa | 63 | 36 | 6 | 6,43 |
| intermediaria | 81 | 56 | 7 | 7,33 |
| intermediaria − detector C | 63 | 45 | 8 | 6,40 |
| intermediaria − cantos_proporcao | 81 | 36 | 4 | 7,42 |
| intermediaria − segmentacao_adaptativa | 81 | 43 | 7 | 7,33 |
| intermediaria + detector_D | 113 | 91 | 7 | 5,20 |
| intermediaria + ocr_linhas_formato | 81 | 56 | 15 | 5,12 |
| **final** | **113** | **91** | **23** | **4,47** |
| final − ranqueamento | 53 | 28 | 6 | 6,12 |

**Leitura.**
- **A1:** só a ampliação importa (63 → 81); a área mínima não tem efeito.
- **A1b:** o ranqueamento sozinho já melhora (81 → 97). Afrouxar filtros sem ranquear **piora** (53): entram mais candidatos grandes e errados, e a regra "maior área" escolhe um deles. As duas mudanças juntas dão 113: o ranqueamento é o que torna seguro aceitar mais candidatos.
- **A2:** o prior de proporção continua o melhor; `minAreaRect` é o pior.
- **A3:** o detector D sozinho eleva localização e estrutura (81 → 113; 56 → 91), mas não a leitura (7), porque o OCR antigo era o gargalo. O OCR novo sozinho dobra as leituras (7 → 15). Juntos: 23. Sem o ranqueamento, a versão final volta ao nível do baseline (6 leituras). As diferenças entre as variantes com OCR antigo em "placa correta" (4 a 8) são pequenas e não conclusivas.
- **Ajuste × teste:** no ajuste, D localizou 132/200 e a final leu 23/200 (baseline 4/200); no teste, 113/200 e 23/200 (baseline 6/200). A queda de localização entre ajuste e teste é moderada, e as conclusões das ablações são as mesmas nos dois conjuntos.

### 7.3 Cadeia automática × oráculo (`resumo_cadeia.csv`, `quadro_por_imagem.csv`)

| Cadeia | Grupo | Localizada | Estrutura OK | Placa correta | Erro char médio |
|---|---|---:|---:|---:|---:|
| Oráculo | todas (200) | 200 (trivial) | 133 | 51 | 2,53 |
| Automática | todas (200) | 113 | 91 | 23 | 4,47 |
| Oráculo | carros (100) | — | 73 | 35 | 2,03 |
| Automática | carros (100) | 61 | 61 | 23 | 2,98 |
| Oráculo | motos (100) | — | 60 | 16 | 3,02 |
| Automática | motos (100) | 52 | 30 | 0 | 5,96 |

| Placa correta por pasta | cars-br | cars-me | motorcycles-br | motorcycles-me |
|---|---:|---:|---:|---:|
| Oráculo | 26/50 | 9/50 | 16/50 | 0/50 |
| Automática | 18/50 | 5/50 | 0/50 | 0/50 |

Erro de cantos nas localizadas: carros 6,5 px (n=61), motos 17,7 px (n=52).

### 7.4 Condições: cenas escuras (cadeia automática)

| Condição | Imagens | Localizada | Placa correta | Estrutura OK com cantos anotados |
|---|---:|---:|---:|---:|
| Clara | 176 | 100 (57%) | 22 (12,5%) | 69% |
| Escura (brilho < 65) | 24 | 13 (54%) | 1 (4%) | 46% |

A detecção quase não muda no escuro; a segmentação e o OCR pioram.

### 7.5 Exemplos qualitativos

![Fig. 1a — Detecção C × D, carro `img_000751`: C escolhe o maior contorno (errado); D escolhe a placa pela segmentação.](figs/fig1_deteccao_CD_img_000751.png)

![Fig. 1b — Detecção C × D, moto `img_021191`.](figs/fig1_deteccao_CD_img_021191.png)

![Fig. 2a — Sucesso, carro `img_000029`: localizada, 7 componentes, lida "OYX4758" (verde: cantos anotados; vermelho: estimados).](figs/fig2_sucesso_img_000029.png)

![Fig. 2b — Falha de OCR, moto escura `img_017785`: caixa deslocada para a esquerda inclui a borda; lido "BFOORB4385" para "ODR4385".](figs/fig2_falha_ocr_img_017785.png)

![Fig. 2c — Falha de localização, carro `img_000634`: D acha a placa, mas a caixa avança sobre a coluna do carro da frente (IoU 0,43 < 0,5); a borda vira componentes extras e o OCR lê "HHTL9713" para "MTL9713". O detector C não achava a placa nesta imagem (IoU 0).](figs/fig2_falha_localizacao_img_000634.png)


## 8. Análise de erros, limitações e ameaças à validade

- **Localização (87 de 200 perdidas):** placas fundidas a grade, farol, para-choque ou objetos vizinhos num único blob, o que gera caixas maiores que a placa (Fig. 2c, IoU 0,43); em motos, reflexos e lanternas competem com a placa. O ranqueamento só escolhe entre os candidatos gerados: quando a placa não vira candidato, ele não ajuda.
- **Cantos em motos:** erro de 17,7 px contra 6,5 px nos carros. A caixa sai deslocada ou maior que a placa; com isso a placa retificada inclui borda e o OCR lê caracteres extras (Fig. 2b). É a principal razão de as motos BR passarem de 16/50 lidas (oráculo) para 0/50 (automática).
- **OCR:** nas 113 localizadas, o texto tem 7 caracteres em 47 casos, 8 em 20 e 6 em 13; 20 leituras erram só 1 caractere. Placas Mercosul vão pior (carros 9/50 com oráculo, contra 26/50 nas brasileiras), e as motos Mercosul ficam em 0/50 mesmo com cantos anotados: a fonte e o fundo texturizado da placa Mercosul de moto não são lidos pelo Tesseract sem treinamento.
- **Contagem ≠ caractere:** das 91 imagens com `estrutura_ok` na cadeia automática, 18 não estavam localizadas (IoU < 0,5): o ranqueamento procura justamente regiões com 7 componentes, então o proxy fica otimista. Três leituras corretas vieram de caixas com IoU < 0,5 (recorte parcial, mas com a placa inteira).
- **Validade:** ajuste e teste vêm do mesmo dataset e das mesmas câmeras; a amostra é estratificada (50 por pasta), não na proporção natural; o diagnóstico inicial no teste orientou quais etapas melhorar (seção 3); diferenças de poucas imagens entre variantes não são conclusivas. Números de segmentação variam um pouco com a versão do OpenCV.
- **Não testado:** outras câmeras e ângulos, placas de cor não padrão, vídeo.

## 9. Atendimento aos objetivos, conclusão e melhorias futuras

| Objetivo específico (proposta) | Situação |
|---|---|
| 1. Pré-processamento | Atendido (bilateral, CLAHE, Gaussiano; equalização global trocada por CLAHE) |
| 2. Detectar a placa comparando abordagens | Atendido com variantes de contornos (A, C, D) e ablações; Haar Cascade não feita (seção 5) |
| 3. Corrigir perspectiva | Atendido (cantos estimados + homografia) |
| 4. Segmentar caracteres | Atendido (3 limiares comparados; adaptativo) |
| 5. Reconhecer e medir no teste | Atendido com limitações: 23/200 placas inteiras, OCR por linha |

**Conclusão.** No teste independente de 200 imagens, a versão final localiza 113 placas (baseline: 63), separa 7 caracteres em 91 (30) e lê 23 placas inteiras (6), com erro médio de 4,47 caracteres (6,43). Os ganhos vêm de duas decisões verificadas por ablação: o ranqueamento dos candidatos pela segmentação, que só funciona junto com filtros mais permissivos, e o OCR por linha com correção de formato. A solução funciona razoavelmente em carros com placa brasileira (18/50 lidas) e falha na leitura de motos (0/100), por erro dos cantos estimados e pela fonte Mercosul.

**Melhorias futuras (não testadas).** Refinar os cantos das motos dentro da caixa (ex.: borda da placa por `minAreaRect` restrito, ou ajuste pela grade de componentes); OCR por componente com classificador ou template; Haar/HOG treinado para placas brasileiras; anotar caixas de caracteres em um subconjunto para medir IoU/Dice por caractere.

## 10. Evolução M1 → M2 → M3 e tratamento do feedback

| Etapa | O que mudou | Evidência |
|---|---|---|
| M1 | Proposta e viabilidade; sem código | `docs/proposta.md` |
| M2 | Amostra de 26 imagens; detecção, segmentação (3 limiares) e métricas com cantos anotados | histórico do Git |
| M3 (1ª versão) | Cadeia automática com cantos estimados, OCR, baseline e ablações, testes; avaliação exploratória nas mesmas 26 imagens | histórico do Git |
| **M3 final** | Dataset completo; ajuste e teste separados (200 + 200); detector D; OCR por linha; precisão/revocação | este relatório, `results/m3_*` |

Feedback recebido na M2 e tratamento na M3:

| Orientação | Ação | Evidência | Situação |
|---|---|---|---|
| Cadeia única: localizar → retificar com cantos estimados → segmentar → OCR | Implementada | `src/pipeline.py`, `results/m3_teste/cadeia/` | Atendido |
| Separar "placa encontrada", "caracteres separados", "texto lido" | Três métricas por imagem | `quadro_por_imagem.csv` | Atendido |
| Priorizar motos e placas pequenas; sem vídeo | Ampliação 2× e detector D (motos 25 → 52 de 100 localizadas); leitura de motos ainda 0 | A1, A1b, 7.3 | Parcial |
| Duas configurações de segmentação nas mesmas imagens; avaliar OCR | Fixo × Otsu × adaptativo; OCR antigo × novo | 7.1, A3 | Atendido |
| Preservar licença do RodoSol | Dataset não versionado; só listas de IDs | `dataset/README.md`, `.gitignore` | Atendido |
| Experimento final: regra atual × variante | Ablações A1, A1b, A3 | 7.2 | Atendido |
| Quadro com IoU, componentes, texto lido e erro; motos e noturnas | CSV por imagem + condição escura | 7.4 | Atendido |
| Devolutiva M1: ≥ 30 imagens | 200 de ajuste + 200 de teste, incluindo carros Mercosul | seção 3 | Atendido |
| Devolutiva M1: distribuir commits | | histórico | Atendido |

## 11. Contribuições dos integrantes e uso de IA generativa

### Contribuições (a preencher pelo grupo, com evidência)

| Integrante | Contribuição efetiva | 
|---|---|
| José Vitor da Rosa |Criação e organização dos relatórios | |
| Kauã Kovalski de Campos |Criação do código | |
| Emanuel Muller Bueno |Revisão do código e execução de testes | |

#### **Divisão por tarefa.**

| Etapa | Tarefa | Evidência | Responsável | 
|---|---|---|---|
| M1 | Proposta, problema e estudo de viabilidade | `docs/proposta.md`; histórico do Git |Kauã Kovalski de Campos | |
| M2 | Amostra anotada, detecção e segmentação iniciais, relatório da M2 | histórico do Git; branch `Pipeline-experimental-base` |José Vitor da Rosa | |
| M3 | Obtenção do dataset completo (licença e download) | `dataset/README.md` |Emanuel Muller Bueno | |
| M3 | Protocolo ajuste/teste e sorteios estratificados | `src/amostra_m3.py`, `dataset/*.csv` |Kauã Kovalski de Campos | |
| M3 | Diagnóstico das falhas do detector e do OCR | seção 3 (ordem do protocolo); Figs. 1–2 |José Vitor da Rosa | |
| M3 | Detector D: filtros, escalas e ranqueamento pela segmentação | `src/pipeline.py` (`detect`, `candidate_score`) |José Vitor da Rosa | |
| M3 | Varredura de parâmetros no ajuste | seção 5; `results/m3_ajuste/` |Emanuel Muller Bueno | |
| M3 | OCR por linha e correção de formato | `src/pipeline.py` (`read_plate`, `fix_format`) |Kauã Kovalski de Campos | |
| M3 | Precisão/revocação e ablações A1b, A2, A3 | `src/experimentos.py`; `results/m3_teste_exp/` |Emanuel Muller Bueno | |
| M3 | Execução do teste final e conferência dos números | `results/m3_teste/` |Emanuel Muller Bueno | |
| M3 | Testes automatizados | `tests/test_pipeline.py` |José Vitor da Rosa | |
| M3 | Figuras e análise de erros | `src/make_figures.py`; seções 7.5 e 8 |José Vitor da Rosa | |
| M3 | Relatório final e README | `docs/relatorio_final.md`, `README.md` |Emanuel Muller Bueno | |
| M3 | Revisão do PR e da versão final | PR `m3-final` → `main` |Kauã Kovalski de Campos | |
| M3-B | Slides, vídeo e demonstração | slides no repositório; link no README |Kauã Kovalski de Campos, José Vitor da Rosa, Emanuel Muller Bueno | |

### Declaração de uso de IA generativa (a preencher pelo grupo)

| Ferramenta | Finalidade | Materiais modificados ou gerados |
|---|---|---|
|Claude (Antropic) | Apoio na integração com o github, redigir o documento "README.md"  |README.md, .gitignore|


## 12. Referências e instruções de reprodução

**Instalação.**

```bash
python -m venv .venv && source .venv/bin/activate     
python -m pip install -r requirements.txt
sudo pacman -S tesseract tesseract-data-eng     
```


```bash
python src/amostra_m3.py                                       python src/amostra_m3.py --semente 7 --excluir dataset/amostra_m3.csv \
       --saida-lista dataset/ajuste_m3.csv --pasta-links dataset_ajuste_m3   # ajuste (semente 7)
python src/amostra_m3.py --so-links dataset/amostra_m3.csv --pasta-links dataset_m3   
```

Os sorteios são determinísticos (mesmas listas a partir do dataset completo);

**Execução.**

```bash
python -m unittest discover -s tests -v                                                   
python src/pipeline.py    --dataset dataset_m3 --output results/m3_teste --split-file dataset/split.csv
python src/experimentos.py --dataset dataset_m3 --output results/m3_teste_exp --split-file dataset/split.csv
python src/experimentos.py --dataset dataset_ajuste_m3 --output results/m3_ajuste --split-file dataset/split.csv
python src/make_figures.py --results results/m3_teste --out docs/figs                   
```

**Referências.**

- Laroca, R.; Cardoso, E. V.; Lucio, D. R.; Estevam, V.; Menotti, D. “On the Cross-dataset Generalization in License Plate Recognition.” VISAPP, 2022.
- RodoSol-ALPR: https://github.com/raysonlaroca/rodosol-alpr-dataset
- OpenCV: https://docs.opencv.org/ · Tesseract OCR: https://github.com/tesseract-ocr/tesseract
