## A1 — Detecção (ablação 2x2: ampliação x área mínima): taxa de localização (IoU ≥ 0,5)

| Config | Avaliação | Todas | Carros | Motos | IoU médio |
|---|---|---|---|---|---|
| A_baseline(esc1.0,area600) | 61/200 | 61/200 | 34/100 | 27/100 | 0.22 |
| so_ampliacao(esc2.0,area600) | 84/200 | 84/200 | 50/100 | 34/100 | 0.31 |
| so_area(esc1.0,area300) | 61/200 | 61/200 | 34/100 | 27/100 | 0.22 |
| C(esc2.0,area300) | 84/200 | 84/200 | 50/100 | 34/100 | 0.31 |

## A1b — Detecção (ablação 2x2: filtros/escalas x ranqueamento): taxa de localização (IoU ≥ 0,5)

| Config | Avaliação | Todas | Carros | Motos | IoU médio |
|---|---|---|---|---|---|
| C(esc2.0,area300) | 84/200 | 84/200 | 50/100 | 34/100 | 0.31 |
| C+ranqueamento | 99/200 | 99/200 | 63/100 | 36/100 | 0.36 |
| D-sem_ranqueamento | 62/200 | 62/200 | 25/100 | 37/100 | 0.25 |
| D_final(esc2+1,afrouxado,ranqueado) | 132/200 | 132/200 | 72/100 | 60/100 | 0.50 |



## A2 — Cantos: erro médio (px) nas detecções localizadas de D

| Método | n | Erro médio (todas) | Erro médio (avaliação) |
|---|---|---|---|
| caixa | 132 | 14.0 | 14.0 (n=132) |
| caixa_proporcao | 132 | 12.9 | 12.9 (n=132) |
| minarearect | 132 | 18.6 | 18.6 (n=132) |


## A3 — Cadeia ponta a ponta (+x: baseline com uma mudança; -x: versão sem uma mudança)

| Variante | Conjunto | n | Localizada | Estrutura OK | Placa correta | Erro char médio |
|---|---|---|---|---|---|---|
| baseline | avaliação | 200 | 61 | 30 | 4 | 7.33 |
| +detector_C | avaliação | 200 | 84 | 30 | 7 | 9.22 |
| +cantos_proporcao | avaliação | 200 | 61 | 37 | 6 | 7.42 |
| +segmentacao_adaptativa | avaliação | 200 | 61 | 36 | 4 | 7.33 |
| intermediaria | avaliação | 200 | 84 | 72 | 10 | 9.02 |
| intermediaria-sem_detector_C | avaliação | 200 | 61 | 45 | 6 | 7.42 |
| intermediaria-sem_cantos_proporcao | avaliação | 200 | 84 | 40 | 7 | 9.22 |
| intermediaria-sem_segmentacao_adaptativa | avaliação | 200 | 84 | 46 | 10 | 9.02 |
| intermediaria+detector_D | avaliação | 200 | 132 | 108 | 8 | 4.81 |
| intermediaria+ocr_linhas_formato | avaliação | 200 | 84 | 72 | 19 | 5.06 |
| final | avaliação | 200 | 132 | 108 | 23 | 4.41 |
| final-sem_ranqueamento | avaliação | 200 | 62 | 37 | 6 | 6.15 |
