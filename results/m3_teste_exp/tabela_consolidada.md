## A1 — Detecção (ablação 2x2: ampliação x área mínima): taxa de localização (IoU ≥ 0,5)

| Config | Avaliação | Todas | Carros | Motos | IoU médio |
|---|---|---|---|---|---|
| A_baseline(esc1.0,area600) | 63/200 | 63/200 | 38/100 | 25/100 | 0.23 |
| so_ampliacao(esc2.0,area600) | 81/200 | 81/200 | 43/100 | 38/100 | 0.30 |
| so_area(esc1.0,area300) | 63/200 | 63/200 | 38/100 | 25/100 | 0.23 |
| C(esc2.0,area300) | 81/200 | 81/200 | 43/100 | 38/100 | 0.30 |

## A1b — Detecção (ablação 2x2: filtros/escalas x ranqueamento): taxa de localização (IoU ≥ 0,5)

| Config | Avaliação | Todas | Carros | Motos | IoU médio |
|---|---|---|---|---|---|
| C(esc2.0,area300) | 81/200 | 81/200 | 43/100 | 38/100 | 0.30 |
| C+ranqueamento | 97/200 | 97/200 | 59/100 | 38/100 | 0.35 |
| D-sem_ranqueamento | 53/200 | 53/200 | 17/100 | 36/100 | 0.23 |
| D_final(esc2+1,afrouxado,ranqueado) | 113/200 | 113/200 | 61/100 | 52/100 | 0.46 |



## A2 — Cantos: erro médio (px) nas detecções localizadas de D

| Método | n | Erro médio (todas) | Erro médio (avaliação) |
|---|---|---|---|
| caixa | 113 | 13.1 | 13.1 (n=113) |
| caixa_proporcao | 113 | 11.7 | 11.7 (n=113) |
| minarearect | 113 | 21.6 | 21.6 (n=113) |


## A3 — Cadeia ponta a ponta (+x: baseline com uma mudança; -x: versão sem uma mudança)

| Variante | Conjunto | n | Localizada | Estrutura OK | Placa correta | Erro char médio |
|---|---|---|---|---|---|---|
| baseline | avaliação | 200 | 63 | 30 | 6 | 6.43 |
| +detector_C | avaliação | 200 | 81 | 33 | 4 | 7.42 |
| +cantos_proporcao | avaliação | 200 | 63 | 37 | 8 | 6.40 |
| +segmentacao_adaptativa | avaliação | 200 | 63 | 36 | 6 | 6.43 |
| intermediaria | avaliação | 200 | 81 | 56 | 7 | 7.33 |
| intermediaria-sem_detector_C | avaliação | 200 | 63 | 45 | 8 | 6.40 |
| intermediaria-sem_cantos_proporcao | avaliação | 200 | 81 | 36 | 4 | 7.42 |
| intermediaria-sem_segmentacao_adaptativa | avaliação | 200 | 81 | 43 | 7 | 7.33 |
| intermediaria+detector_D | avaliação | 200 | 113 | 91 | 7 | 5.20 |
| intermediaria+ocr_linhas_formato | avaliação | 200 | 81 | 56 | 15 | 5.12 |
| final | avaliação | 200 | 113 | 91 | 23 | 4.47 |
| final-sem_ranqueamento | avaliação | 200 | 53 | 28 | 6 | 6.12 |
