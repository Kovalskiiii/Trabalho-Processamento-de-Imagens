#!/usr/bin/env python3
"""ALPR didático: localizar placa -> estimar cantos -> retificar -> segmentar -> OCR.

Métricas por etapa: IoU da caixa (localizada se >= 0,5), erro dos cantos (px), estrutura de
caracteres (7; motos 3+4) e texto lido (placa correta, Levenshtein). A cadeia 'oraculo' retifica
pelos cantos anotados; a 'automatica' usa só o que o programa estima.
Uso: python src/pipeline.py --dataset dataset_m3 --output results/m3_teste --split-file dataset/split.csv
"""
from pathlib import Path
import argparse, csv, re
import cv2
import numpy as np

try:
    import pytesseract
except ImportError:
    pytesseract = None

EXPECTED_CHARS = 7
SEG = dict(fixed_t=120, adaptive_block=31, adaptive_c=10, open_k=2,
           h_min=0.22, h_max=0.95, w_max_ratio=1.0, w_min=0.02, margin=0.04)
# A = baseline; C = intermediário (ampliação 2x); D = final (parâmetros escolhidos em dataset/ajuste_m3.csv)
DET_CONFIGS = {
    'A_esc1.0_area600': dict(scale=1.0, min_area=600, aspect_min=1.0, aspect_max=5.5),
    'C_esc2.0_area300': dict(scale=2.0, min_area=300, aspect_min=1.0, aspect_max=5.5),
    'D_esc2+1_rank': dict(scales=(2.0, 1.0), min_area=300, aspect_min=1.0, aspect_max=7.0,
                          fill_min=0.3, max_cands=15, rank=True),
}
CHAIN_DET = 'D_esc2+1_rank'
SEG_METHOD = 'adaptativo'
CORNER_METHOD = 'caixa_proporcao'
OCR_METHOD = 'linhas_formato'
OCR_CROP = dict(one_line_top=0.15, two_line_top=0.25, two_line_split=0.58, bottom=0.97)  # fração da altura
DARK_BRIGHTNESS = 65
ONE_LINE, TWO_LINE = (300, 100), (200, 170)


def load_annotation(txt_path):
    info = {}
    for line in Path(txt_path).read_text(encoding='utf-8').splitlines():
        k, _, v = line.partition(':')
        info[k.strip()] = v.strip()
    info['corners'] = np.array([[int(a) for a in p.split(',')] for p in info['corners'].split()], np.float32)
    return info


def list_samples(dataset_dir):
    return [(f.stem, f.parent.name, f) for f in sorted(Path(dataset_dir).glob('*/img_*.jpg'))]


def load_split(samples, split_file):
    """Ids fora do split.csv entram na avaliação; sem arquivo, índice % 3 == 0 vai para o ajuste."""
    known = {}
    sf = Path(split_file)
    if sf.exists():
        with sf.open(encoding='utf-8') as f:
            known = {r['id']: r['conjunto'] for r in csv.DictReader(f)}
    split = {}
    for i, (sid, _, _) in enumerate(samples):
        split[sid] = known.get(sid, 'avaliacao' if known else ('ajuste' if i % 3 == 0 else 'avaliacao'))
    if not sf.exists():
        write_csv(sf, [dict(id=s, conjunto=split[s]) for s, _, _ in samples])
    return split


def iou(a, b):
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    iw = max(0, min(ax + aw, bx + bw) - max(ax, bx)); ih = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = iw * ih
    return inter / (aw * ah + bw * bh - inter) if inter else 0.0


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def detect_candidates(img, scale, min_area, aspect_min, aspect_max, max_cands=5, fill_min=0.5):
    if scale != 1.0:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 9, 75, 75)
    edges = cv2.Sobel(gray, cv2.CV_8U, 1, 0, ksize=3)
    _, b = cv2.threshold(edges, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    k = lambda w, h: cv2.getStructuringElement(cv2.MORPH_RECT, (max(1, int(w * scale)), max(1, int(h * scale))))
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, k(25, 5))
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, k(5, 3))
    cnts, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cands = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        fill = cv2.contourArea(c) / (w * h)
        if h > 10 * scale and aspect_min <= w / h <= aspect_max and w * h >= min_area * scale ** 2 and fill > fill_min:
            cands.append((w * h * fill, tuple(int(round(v / scale)) for v in (x, y, w, h))))
    cands.sort(reverse=True)
    return [r for _, r in cands[:max_cands]]


def candidate_score(img, box):
    """Escore pelos componentes da placa retificada: -|n-7|, -1 se CV das alturas > 0,2, +1 se a estrutura confere."""
    corners, _ = corners_from_box(box)
    seg = segment(rectify(img, corners), 'adaptativo')
    hs = np.array([c['h'] for c in seg['chars']], float)
    cv_h = hs.std() / hs.mean() if len(hs) > 1 else 1.0
    return -abs(len(hs) - EXPECTED_CHARS) - int(cv_h > 0.2) + structure_ok(seg)


def detect(img, cfg):
    """Candidatos em ordem de área; com rank=True, reordenados por candidate_score (empate mantém a área)."""
    if 'scales' not in cfg:
        return detect_candidates(img, **cfg)
    cands = []
    for s in cfg['scales']:
        cands += detect_candidates(img, s, cfg['min_area'], cfg['aspect_min'], cfg['aspect_max'],
                                   cfg['max_cands'], cfg['fill_min'])
    cands = sorted(dict.fromkeys(cands), key=lambda b: b[2] * b[3], reverse=True)
    if cfg.get('rank'):
        cands.sort(key=lambda b: candidate_score(img, b), reverse=True)
    return cands


def run_detection(samples, data, out_dir, split):
    rows = []
    (out_dir / 'deteccao').mkdir(parents=True, exist_ok=True)
    for sid, folder, path in samples:
        img, ann, gt = data[sid]['img'], data[sid]['ann'], data[sid]['gt_box']
        for name, cfg in DET_CONFIGS.items():
            cands = detect(img, cfg)
            ious = [iou(c, gt) for c in cands[:5]]
            top1 = ious[0] if ious else 0.0
            rows.append(dict(id=sid, pasta=folder, tipo=ann['type'], layout=ann['layout'], conjunto=split[sid],
                             escura=data[sid]['escura'], config=name, n_candidatos=len(cands),
                             emitiu=int(bool(cands)),
                             iou_top1=round(top1, 3), iou_melhor_de_5=round(max(ious, default=0.0), 3),
                             detectou_iou50_top1=int(top1 >= 0.5)))
            vis = img.copy()
            cv2.rectangle(vis, gt[:2], (gt[0] + gt[2], gt[1] + gt[3]), (0, 255, 0), 2)
            for i, (x, y, w, h) in enumerate(cands[:5]):
                cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 0, 255) if i == 0 else (0, 165, 255), 1)
            cv2.imwrite(str(out_dir / 'deteccao' / f'{sid}_{name[0]}.jpg'), vis)
    return rows


def order_corners(pts):
    pts = np.array(pts, np.float32)
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], np.float32)


def box_corners(box):
    x, y, w, h = box
    return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], np.float32)


def corners_from_box(box, plate_aspect=3.05):
    """Placa de 1 linha (w/h > 2,3) tem ~40:13; a caixa corta a faixa superior, então estende para cima."""
    x, y, w, h = box
    if w / h > 2.3 and w / plate_aspect > h:
        y, h = y - (w / plate_aspect - h), w / plate_aspect
    return box_corners((x, y, w, h)), 'caixa_proporcao'


def estimate_corners(img, box, method='caixa_proporcao', margin=0.25):
    if method == 'caixa_proporcao':
        return corners_from_box(box)
    if method == 'caixa':
        return box_corners(box), 'caixa'
    x, y, w, h = box
    mx, my = int(w * margin), int(h * margin)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(img.shape[1], x + w + mx), min(img.shape[0], y + h + my)
    roi = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    roi = cv2.createCLAHE(2.0, (4, 4)).apply(cv2.GaussianBlur(roi, (3, 3), 0))
    best = None
    for inv in (False, True):
        flag = cv2.THRESH_BINARY_INV if inv else cv2.THRESH_BINARY
        m = cv2.threshold(roi, 0, 255, flag + cv2.THRESH_OTSU)[1]
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            a = cv2.contourArea(c)
            if 0.5 * w * h <= a <= 2.0 * w * h:
                cx, cy = (c.reshape(-1, 2).mean(0) + (x0, y0))
                if abs(cx - (x + w / 2)) < 0.35 * w and abs(cy - (y + h / 2)) < 0.35 * h:
                    score = a / (w * h)
                    if best is None or abs(score - 1) < abs(best[0] - 1):
                        best = (score, c)
    if best is None:
        return box_corners(box), 'caixa'
    rect = cv2.minAreaRect(best[1] + np.array([[x0, y0]]))
    return order_corners(cv2.boxPoints(rect)), 'minAreaRect'


def plate_size(corners):
    w = (np.linalg.norm(corners[1] - corners[0]) + np.linalg.norm(corners[2] - corners[3])) / 2
    h = (np.linalg.norm(corners[3] - corners[0]) + np.linalg.norm(corners[2] - corners[1])) / 2
    return ONE_LINE if h > 0 and w / h > 2.0 else TWO_LINE


def rectify(img, corners):
    w, h = plate_size(corners)
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(corners.astype(np.float32), dst), (w, h),
                               flags=cv2.INTER_CUBIC)


def binarize(blur, method, p):
    if method == 'fixo':
        return cv2.threshold(blur, p['fixed_t'], 255, cv2.THRESH_BINARY_INV)[1]
    if method == 'otsu':
        return cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    return cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV,
                                 p['adaptive_block'], p['adaptive_c'])


def segment(plate, method, p=SEG):
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(gray)
    blur = cv2.GaussianBlur(clahe, (3, 3), 0)
    mask = binarize(blur, method, p)
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (p['open_k'],) * 2))
    H, W = opened.shape
    n, labels, stats, cents = cv2.connectedComponentsWithStats(opened, connectivity=8)
    chars = []
    for i in range(1, n):
        x, y, w, h, area = map(int, stats[i])
        touches = x <= p['margin'] * W * 0.25 or y <= 0 or x + w >= W - 1 or y + h >= H - 1
        if (p['h_min'] * H <= h <= p['h_max'] * H and w <= p['w_max_ratio'] * h
                and w >= p['w_min'] * W and not touches):
            comp = (labels == i).astype(np.uint8)
            cnt = max(cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
            chars.append(dict(x=x, y=y, w=w, h=h, area_px=area, perimetro_px=round(cv2.arcLength(cnt, True), 1),
                              razao_aspecto=round(w / h, 3), cx=round(float(cents[i][0]), 1),
                              cy=round(float(cents[i][1]), 1)))
    two_line = W / H < 2.0
    chars.sort(key=lambda c: ((c['cy'] > H / 2) if two_line else 0, c['x']))
    return dict(gray=gray, clahe=clahe, mask=mask, opened=opened, chars=chars, two_line=two_line, H=H)


def structure_ok(seg):
    ch = seg['chars']
    if seg['two_line']:
        top = sum(c['cy'] <= seg['H'] / 2 for c in ch)
        return int(len(ch) == 7 and top == 3)
    return int(len(ch) == 7)


def consistent_geometry(seg):
    ch = seg['chars']
    if not structure_ok(seg):
        return 0
    hs = np.array([c['h'] for c in ch], float)
    return int(hs.std() / hs.mean() <= 0.2)


def plate_two_line(plate):
    return plate.shape[1] / plate.shape[0] < 2.0


WHITELIST = '-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
PLATE_RE = re.compile(r'^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$')
TO_LETTER = {'0': 'O', '1': 'I', '2': 'Z', '4': 'A', '5': 'S', '6': 'G', '7': 'T', '8': 'B'}
TO_DIGIT = {**{v: k for k, v in TO_LETTER.items()}, 'Q': '0', 'D': '0', 'U': '0'}


def fix_format(text):
    """Posições 1-3 viram letra e 4, 6, 7 viram dígito; a 5 fica como lida (Mercosul ou padrão antigo)."""
    if len(text) != EXPECTED_CHARS:
        return text
    return ''.join(TO_LETTER.get(c, c) if i < 3 else c if i == 4 else TO_DIGIT.get(c, c) for i, c in enumerate(text))


def _tesseract(gray, psm, method='otsu'):
    g = cv2.GaussianBlur(cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), (3, 3), 0)
    if method == 'otsu':
        bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    else:
        bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 61, 15)
    bw = cv2.copyMakeBorder(bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    return re.sub(r'[^A-Z0-9]', '', pytesseract.image_to_string(bw, config=f'--psm {psm} {WHITELIST}').upper())


def _read_lines(plate, method):
    g = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY); H = g.shape[0]; c = OCR_CROP
    if plate_two_line(plate):
        return (_tesseract(g[int(c['two_line_top'] * H):int(c['two_line_split'] * H)], 7, method)
                + _tesseract(g[int(c['two_line_split'] * H):int(c['bottom'] * H)], 7, method))
    return _tesseract(g[int(c['one_line_top'] * H):int(c['bottom'] * H)], 7, method)


def read_plate(plate, method=None):
    """'placa_inteira' (baseline) ou 'linhas_formato' (final: por linha, correção de formato, fallback adaptativo)."""
    if pytesseract is None:
        return None
    method = method or OCR_METHOD
    try:
        if method == 'placa_inteira':
            gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
            return _tesseract(gray, 6 if plate_two_line(plate) else 7)
        texts = []
        for binar in ('otsu', 'adaptativo'):
            t = fix_format(_read_lines(plate, binar))
            if PLATE_RE.match(t):
                return t
            texts.append(t)
        return min(texts, key=lambda t: abs(len(t) - EXPECTED_CHARS))
    except pytesseract.TesseractNotFoundError:
        return None


def run_chains(samples, data, out_dir, split, seg_params=SEG):
    rows = []
    for sid, folder, path in samples:
        d = data[sid]; img, ann, gt_box = d['img'], d['ann'], d['gt_box']
        cands = detect(img, DET_CONFIGS[CHAIN_DET])
        top = cands[0] if cands else None
        for chain in ('oraculo', 'automatica'):
            base = dict(id=sid, cadeia=chain, tipo=ann['type'], layout=ann['layout'], conjunto=split[sid],
                        escura=d['escura'], brilho=d['brilho'])
            if chain == 'oraculo':
                corners, origem, box = ann['corners'], 'anotado', gt_box
            elif top is None:
                rows.append(dict(base, iou=0.0, localizada=0, origem_cantos='', erro_cantos_px='',
                                 n_componentes=0, estrutura_ok=0, geometria_consistente=0,
                                 texto_lido='', erro_char=EXPECTED_CHARS, placa_correta=0))
                continue
            else:
                box = top; corners, origem = estimate_corners(img, box, CORNER_METHOD)
            plate = rectify(img, corners)
            seg = segment(plate, SEG_METHOD, seg_params)
            text = read_plate(plate)
            exp = re.sub(r'[^A-Z0-9]', '', ann['plate'].upper())
            ok_iou = iou(box, gt_box)
            rows.append(dict(base, iou=round(ok_iou, 3), localizada=int(ok_iou >= 0.5), origem_cantos=origem,
                             erro_cantos_px=round(float(np.linalg.norm(corners - ann['corners'], axis=1).mean()), 1),
                             n_componentes=len(seg['chars']), estrutura_ok=structure_ok(seg),
                             geometria_consistente=consistent_geometry(seg),
                             texto_lido='' if text is None else text,
                             erro_char=levenshtein(text, exp) if text is not None else '',
                             placa_correta=int(text == exp) if text is not None else ''))
            cdir = out_dir / 'cadeia' / sid / chain; cdir.mkdir(parents=True, exist_ok=True)
            vis = img.copy()
            cv2.polylines(vis, [ann['corners'].astype(np.int32)], True, (0, 255, 0), 2)
            cv2.polylines(vis, [corners.astype(np.int32)], True, (0, 0, 255), 1)
            cv2.imwrite(str(cdir / '01_cantos.jpg'), vis)
            cv2.imwrite(str(cdir / '02_retificada.png'), plate)
            vc = cv2.cvtColor(seg['gray'], cv2.COLOR_GRAY2BGR)
            for c in seg['chars']:
                cv2.rectangle(vc, (c['x'], c['y']), (c['x'] + c['w'] - 1, c['y'] + c['h'] - 1), (0, 200, 0), 1)
            cv2.imwrite(str(cdir / '03_componentes.png'), vc)
    return rows


def run_segmentation(samples, data, out_dir, split, p=SEG):
    rows, desc = [], []
    for sid, folder, path in samples:
        ann = data[sid]['ann']
        plate = rectify(data[sid]['img'], ann['corners'])
        sdir = out_dir / 'segmentacao' / sid; sdir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(sdir / '01_placa_retificada.png'), plate)
        for method in ('fixo', 'otsu', 'adaptativo'):
            r = segment(plate, method, p)
            if method == 'fixo':
                cv2.imwrite(str(sdir / '02_clahe.png'), r['clahe'])
            cv2.imwrite(str(sdir / f'03_mascara_{method}.png'), r['mask'])
            cv2.imwrite(str(sdir / f'04_abertura_{method}.png'), r['opened'])
            vis = cv2.cvtColor(r['gray'], cv2.COLOR_GRAY2BGR)
            for c in r['chars']:
                cv2.rectangle(vis, (c['x'], c['y']), (c['x'] + c['w'] - 1, c['y'] + c['h'] - 1), (0, 200, 0), 1)
            cv2.imwrite(str(sdir / f'05_componentes_{method}.png'), vis)
            n = len(r['chars'])
            rows.append(dict(id=sid, tipo=ann['type'], layout=ann['layout'], conjunto=split[sid], config=method,
                             n_esperado=EXPECTED_CHARS, n_detectado=n, erro_contagem=n - EXPECTED_CHARS,
                             erro_abs=abs(n - EXPECTED_CHARS), acerto_exato=int(n == EXPECTED_CHARS),
                             estrutura_ok=structure_ok(r)))
            for j, c in enumerate(r['chars']):
                desc.append(dict(id=sid, config=method, ordem=j + 1, **c))
    return rows, desc


def write_csv(path, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, restval=''); w.writeheader(); w.writerows(rows)


def summarize(rows, keys, fields):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys), []).append(r)
    out = []
    for g, rs in sorted(groups.items()):
        d = dict(zip(keys, g)); d['n_imagens'] = len(rs)
        for f in fields:
            vals = [float(r[f]) for r in rs if r[f] != '']
            d[f] = round(float(np.mean(vals)), 3) if vals else ''
        out.append(d)
    return out


def precision_recall(det_rows):
    """Top-1 por imagem: VP se IoU >= 0,5, FP se emitiu abaixo disso, FN se a placa não casou."""
    groups = {}
    for r in det_rows:
        for g in ('todas', r['tipo'], r['pasta']):
            groups.setdefault((r['config'], g), []).append(r)
    out = []
    for (cfg, g), rs in sorted(groups.items()):
        vp = sum(r['detectou_iou50_top1'] for r in rs); em = sum(r['emitiu'] for r in rs)
        out.append(dict(config=cfg, grupo=g, n_imagens=len(rs), emitidas=em, vp=vp, fp=em - vp, fn=len(rs) - vp,
                        precisao=round(vp / em, 3) if em else '', revocacao=round(vp / len(rs), 3)))
    return out


def load_data(samples):
    data = {}
    for sid, folder, path in samples:
        img = cv2.imread(str(path)); ann = load_annotation(path.with_suffix('.txt'))
        br = float(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean())
        data[sid] = dict(img=img, ann=ann, gt_box=cv2.boundingRect(ann['corners'].astype(np.int32)),
                         brilho=round(br, 1), escura=int(br < DARK_BRIGHTNESS))
    return data


def main():
    global CORNER_METHOD
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dataset', default='dataset', help='Pasta com subpastas img_*.jpg + img_*.txt')
    ap.add_argument('--output', default='results', help='Diretório de resultados')
    ap.add_argument('--corner-method', default='caixa_proporcao', choices=['caixa_proporcao', 'caixa', 'minarearect'])
    ap.add_argument('--split-file', default=None, help='CSV id,conjunto (padrão: <dataset>/split.csv)')
    args = ap.parse_args()
    CORNER_METHOD = args.corner_method
    samples = list_samples(args.dataset)
    if not samples:
        raise SystemExit(f'Nenhuma imagem em {args.dataset}/*/img_*.jpg')
    if pytesseract is None:
        print('AVISO: pytesseract ausente; OCR desativado (texto_lido vazio).')
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    split = load_split(samples, args.split_file or Path(args.dataset) / 'split.csv')
    data = load_data(samples)

    det = run_detection(samples, data, out, split)
    write_csv(out / 'metricas_deteccao.csv', det)
    write_csv(out / 'resumo_deteccao.csv',
              summarize(det, ['config', 'tipo'], ['iou_top1', 'iou_melhor_de_5', 'detectou_iou50_top1'])
              + summarize(det, ['config', 'escura'], ['iou_top1', 'detectou_iou50_top1']))
    write_csv(out / 'precisao_revocacao_deteccao.csv', precision_recall(det))
    seg, desc = run_segmentation(samples, data, out, split)
    write_csv(out / 'metricas_segmentacao.csv', seg)
    write_csv(out / 'descritores_componentes.csv', desc)
    write_csv(out / 'resumo_segmentacao_por_conjunto.csv',
              summarize(seg, ['conjunto', 'config'], ['erro_abs', 'acerto_exato', 'estrutura_ok']))
    write_csv(out / 'resumo_segmentacao_por_tipo.csv',
              summarize(seg, ['tipo', 'config'], ['erro_abs', 'acerto_exato', 'estrutura_ok']))
    chain = run_chains(samples, data, out, split)
    write_csv(out / 'quadro_por_imagem.csv', chain)
    f = ['localizada', 'iou', 'erro_cantos_px', 'estrutura_ok', 'geometria_consistente', 'erro_char', 'placa_correta']
    only_loc = [r for r in chain if r['cadeia'] == 'automatica' and r['localizada'] == 1]
    write_csv(out / 'resumo_cadeia.csv',
              summarize(chain, ['cadeia', 'conjunto'], f) + summarize(chain, ['cadeia', 'tipo'], f)
              + summarize(chain, ['cadeia', 'escura'], f)
              + [dict(r, cadeia='automatica_so_localizadas') for r in summarize(
                  only_loc, ['tipo'], ['erro_cantos_px', 'estrutura_ok', 'geometria_consistente', 'erro_char', 'placa_correta'])])
    n_aj = sum(v == 'ajuste' for v in split.values())
    print(f'Imagens: {len(samples)} (ajuste={n_aj}, avaliacao={len(samples) - n_aj}); OCR={"on" if pytesseract else "off"}')
    print(f'Resultados em: {out.resolve()}')


if __name__ == '__main__':
    main()
