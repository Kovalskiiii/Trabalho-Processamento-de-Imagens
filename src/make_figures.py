#!/usr/bin/env python3
"""Figuras do relatório a partir da saída de src/pipeline.py.
  python src/make_figures.py --results results/m3_teste --out docs/figs
"""
from pathlib import Path
import argparse, csv
import cv2
import numpy as np


def label(img, text):
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR) if img.ndim == 2 else img.copy()
    cv2.rectangle(img, (0, 0), (img.shape[1], 16), (0, 0, 0), -1)
    cv2.putText(img, text, (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def chain_fig(results, sid, out_path, title):
    c = Path(results) / 'cadeia' / sid / 'automatica'
    ov = cv2.resize(cv2.imread(str(c / '01_cantos.jpg')), (640, 360))
    pl = cv2.imread(str(c / '02_retificada.png')); cp = cv2.imread(str(c / '03_componentes.png'))
    side = np.vstack([label(cv2.resize(pl, (320, 180)), 'retificada (cantos estimados)'),
                      label(cv2.resize(cp, (320, 180)), 'componentes')])
    cv2.imwrite(str(out_path), np.hstack([label(ov, title), side]))


def figures(results, out):
    """fig1: C erra e D acerta na mesma imagem; fig2: sucesso e falhas da cadeia automática."""
    res = Path(results)
    det = list(csv.DictReader((res / 'metricas_deteccao.csv').open(encoding='utf-8')))
    q = [r for r in csv.DictReader((res / 'quadro_por_imagem.csv').open(encoding='utf-8')) if r['cadeia'] == 'automatica']
    by = {(r['id'], r['config'][0]): r for r in det}
    fixed = sorted({i for (i, k) in by if k == 'C' and by[(i, 'C')]['detectou_iou50_top1'] == '0'
                    and by[(i, 'D')]['detectou_iou50_top1'] == '1'})
    picks = {}
    for pasta in ('cars', 'motorcycles'):
        s = next((i for i in fixed if by[(i, 'D')]['pasta'].startswith(pasta)), None)
        if s:
            picks[pasta] = s
    for pasta, sid in picks.items():
        c_ = cv2.resize(cv2.imread(str(res / 'deteccao' / f'{sid}_C.jpg')), (640, 360))
        d_ = cv2.resize(cv2.imread(str(res / 'deteccao' / f'{sid}_D.jpg')), (640, 360))
        cv2.imwrite(str(out / f'fig1_deteccao_CD_{sid}.png'),
                    np.hstack([label(c_, 'C: maior area'), label(d_, 'D: ranqueado pela segmentacao')]))
    cases = [('sucesso', lambda r: r['placa_correta'] == '1'),
             ('falha_ocr', lambda r: r['localizada'] == '1' and r['placa_correta'] == '0' and r['tipo'] == 'motorcycle'),
             ('falha_localizacao', lambda r: r['localizada'] == '0')]
    for name, f in cases:
        r = next((r for r in q if f(r)), None)
        if r:
            chain_fig(results, r['id'], out / f'fig2_{name}_{r["id"]}.png',
                      f'{name}: lido "{r["texto_lido"]}" | verde anotado, vermelho estimado')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--results', default='results/m3_teste'); ap.add_argument('--out', default='docs/figs')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    figures(a.results, out)
