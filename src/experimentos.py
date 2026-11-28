#!/usr/bin/env python3
"""Baseline e ablações (mesmas imagens e métricas).

A1  detector: ampliação x área mínima.      A1b detector: filtros/escalas x ranqueamento.
A2  cantos: caixa x caixa_proporcao x minAreaRect, nas localizadas de D.
A3  cadeia: baseline com uma mudança por vez; versões intermediária e final sem uma mudança por vez.
Uso: python src/experimentos.py --dataset dataset_m3 --output results/m3_teste_exp --split-file dataset/split.csv
"""
from pathlib import Path
import argparse, re
import numpy as np
import pipeline as P

DET_GRID = {
    'A_baseline(esc1.0,area600)': dict(scale=1.0, min_area=600, aspect_min=1.0, aspect_max=5.5),
    'so_ampliacao(esc2.0,area600)': dict(scale=2.0, min_area=600, aspect_min=1.0, aspect_max=5.5),
    'so_area(esc1.0,area300)': dict(scale=1.0, min_area=300, aspect_min=1.0, aspect_max=5.5),
    'C(esc2.0,area300)': dict(scale=2.0, min_area=300, aspect_min=1.0, aspect_max=5.5),
}
_D = P.DET_CONFIGS['D_esc2+1_rank']
DET_GRID_M3 = {
    'C(esc2.0,area300)': DET_GRID['C(esc2.0,area300)'],
    'C+ranqueamento': dict(scales=(2.0,), min_area=300, aspect_min=1.0, aspect_max=5.5, fill_min=0.5,
                           max_cands=5, rank=True),
    'D-sem_ranqueamento': dict(_D, rank=False),
    'D_final(esc2+1,afrouxado,ranqueado)': _D,
}
DETECTORS = {**DET_GRID, **DET_GRID_M3}
A, C, D = 'A_baseline(esc1.0,area600)', 'C(esc2.0,area300)', 'D_final(esc2+1,afrouxado,ranqueado)'
OLD, NEW = 'placa_inteira', 'linhas_formato'
VARIANTS = {  # detector, cantos, segmentação, OCR
    'baseline': (A, 'caixa', 'fixo', OLD),
    '+detector_C': (C, 'caixa', 'fixo', OLD),
    '+cantos_proporcao': (A, 'caixa_proporcao', 'fixo', OLD),
    '+segmentacao_adaptativa': (A, 'caixa', 'adaptativo', OLD),
    'intermediaria': (C, 'caixa_proporcao', 'adaptativo', OLD),
    'intermediaria-sem_detector_C': (A, 'caixa_proporcao', 'adaptativo', OLD),
    'intermediaria-sem_cantos_proporcao': (C, 'caixa', 'adaptativo', OLD),
    'intermediaria-sem_segmentacao_adaptativa': (C, 'caixa_proporcao', 'fixo', OLD),
    'intermediaria+detector_D': (D, 'caixa_proporcao', 'adaptativo', OLD),
    'intermediaria+ocr_linhas_formato': (C, 'caixa_proporcao', 'adaptativo', NEW),
    'final': (D, 'caixa_proporcao', 'adaptativo', NEW),
    'final-sem_ranqueamento': ('D-sem_ranqueamento', 'caixa_proporcao', 'adaptativo', NEW),
}
_CACHE = {}


def candidates(img_id, img, det_name):
    key = (img_id, det_name)
    if key not in _CACHE:
        _CACHE[key] = P.detect(img, DETECTORS[det_name])
    return _CACHE[key]


def load_all(dataset, split_file):
    samples = P.list_samples(dataset)
    split = P.load_split(samples, split_file or Path(dataset) / 'split.csv')
    return samples, split, P.load_data(samples)


def ablation_detection(samples, split, data):
    rows = []
    for sid, _, _ in samples:
        d = data[sid]
        for name in DETECTORS:
            c = candidates(sid, d['img'], name)
            v = P.iou(c[0], d['gt_box']) if c else 0.0
            rows.append(dict(id=sid, tipo=d['ann']['type'], conjunto=split[sid], config=name,
                             iou_top1=round(v, 3), localizada=int(v >= 0.5)))
    return rows


def ablation_corners(samples, split, data):
    rows = []
    for sid, _, _ in samples:
        d = data[sid]; c = candidates(sid, d['img'], D)
        if not c or P.iou(c[0], d['gt_box']) < 0.5:
            continue
        for m in ('caixa', 'caixa_proporcao', 'minarearect'):
            corners, _ = P.estimate_corners(d['img'], c[0], m)
            rows.append(dict(id=sid, tipo=d['ann']['type'], conjunto=split[sid], metodo=m,
                             erro_cantos_px=round(float(np.linalg.norm(corners - d['ann']['corners'], axis=1).mean()), 2)))
    return rows


def run_variant(samples, split, data, det_name, corner_m, seg_m, ocr_m):
    rows = []
    for sid, _, _ in samples:
        d = data[sid]; ann = d['ann']
        c = candidates(sid, d['img'], det_name)
        base = dict(id=sid, tipo=ann['type'], conjunto=split[sid])
        if not c:
            rows.append(dict(base, localizada=0, estrutura_ok=0, erro_char=P.EXPECTED_CHARS, placa_correta=0)); continue
        corners, _ = P.estimate_corners(d['img'], c[0], corner_m)
        plate = P.rectify(d['img'], corners)
        seg = P.segment(plate, seg_m)
        text = P.read_plate(plate, ocr_m) or ''
        exp = re.sub(r'[^A-Z0-9]', '', ann['plate'].upper())
        rows.append(dict(base, localizada=int(P.iou(c[0], d['gt_box']) >= 0.5), estrutura_ok=P.structure_ok(seg),
                         erro_char=P.levenshtein(text, exp), placa_correta=int(text == exp)))
    return rows


def ablation_chain(samples, split, data):
    rows = []
    for name, (det, cm, sm, om) in VARIANTS.items():
        for r in run_variant(samples, split, data, det, cm, sm, om):
            rows.append(dict(variante=name, **r))
    return rows


def agg(rows, key, fields, filt=lambda r: True):
    out = {}
    for r in rows:
        if filt(r):
            out.setdefault(key(r), []).append(r)
    return {k: {'n': len(v), **{f: float(np.mean([x[f] for x in v])) for f in fields}} for k, v in out.items()}


def md_table(header, body):
    return '\n'.join(['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
                     + ['| ' + ' | '.join(map(str, b)) + ' |' for b in body])


def consolidated(det, cor, chain):
    ev = lambda r: r['conjunto'] == 'avaliacao'
    cnt = lambda a: f"{a['localizada'] * a['n']:.0f}/{a['n']}"
    out = []
    for title, grid in (('A1 — Detecção (ablação 2x2: ampliação x área mínima)', DET_GRID),
                        ('A1b — Detecção (ablação 2x2: filtros/escalas x ranqueamento)', DET_GRID_M3)):
        out.append(det_table(det, title, grid, ev, cnt))
    out.append('\n\n## A2 — Cantos: erro médio (px) nas detecções localizadas de D\n')
    body = []
    for m in ('caixa', 'caixa_proporcao', 'minarearect'):
        a = agg(cor, lambda r: r['metodo'], ['erro_cantos_px'], lambda r, m=m: r['metodo'] == m)[m]
        e = agg(cor, lambda r: r['metodo'], ['erro_cantos_px'], lambda r, m=m: r['metodo'] == m and ev(r))[m]
        body.append([m, a['n'], f"{a['erro_cantos_px']:.1f}", f"{e['erro_cantos_px']:.1f} (n={e['n']})"])
    out.append(md_table(['Método', 'n', 'Erro médio (todas)', 'Erro médio (avaliação)'], body))
    out.append('\n\n## A3 — Cadeia ponta a ponta (+x: baseline com uma mudança; -x: versão sem uma mudança)\n')
    body = []
    for name in VARIANTS:
        sel = [r for r in chain if r['variante'] == name]
        for lab, f in (('avaliação', ev), ('todas', lambda r: True)):
            s = [r for r in sel if f(r)]
            if lab == 'todas' and len(s) == len([r for r in sel if ev(r)]):
                continue
            body.append([name, lab, len(s), sum(r['localizada'] for r in s), sum(r['estrutura_ok'] for r in s),
                         sum(r['placa_correta'] for r in s), f"{np.mean([r['erro_char'] for r in s]):.2f}"])
    out.append(md_table(['Variante', 'Conjunto', 'n', 'Localizada', 'Estrutura OK', 'Placa correta', 'Erro char médio'], body))
    return '\n'.join(out) + '\n'


def det_table(det, title, grid, ev, cnt):
    out = [f'## {title}: taxa de localização (IoU ≥ 0,5)\n']
    body = []
    for name in grid:
        a = agg(det, lambda r: r['config'], ['localizada', 'iou_top1'], lambda r, n=name: r['config'] == n)[name]
        e = agg(det, lambda r: r['config'], ['localizada'], lambda r, n=name: r['config'] == n and ev(r))[name]
        c = agg(det, lambda r: r['tipo'], ['localizada'], lambda r, n=name: r['config'] == n)
        body.append([name, cnt(e), cnt(a), cnt(c['car']), cnt(c['motorcycle']), f"{a['iou_top1']:.2f}"])
    out.append(md_table(['Config', 'Avaliação', 'Todas', 'Carros', 'Motos', 'IoU médio'], body))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dataset', default='dataset'); ap.add_argument('--output', default='results')
    ap.add_argument('--split-file', default=None)
    a = ap.parse_args()
    samples, split, data = load_all(a.dataset, a.split_file)
    out = Path(a.output); out.mkdir(parents=True, exist_ok=True)
    det = ablation_detection(samples, split, data); cor = ablation_corners(samples, split, data)
    chain = ablation_chain(samples, split, data)
    P.write_csv(out / 'ablacao_deteccao.csv', det); P.write_csv(out / 'ablacao_cantos.csv', cor)
    P.write_csv(out / 'ablacao_cadeia.csv', chain)
    (out / 'tabela_consolidada.md').write_text(consolidated(det, cor, chain), encoding='utf-8')
    print((out / 'tabela_consolidada.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
