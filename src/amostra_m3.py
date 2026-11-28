#!/usr/bin/env python3
"""Sorteio estratificado (N por pasta, semente fixa) e montagem de pastas de links para o pipeline.

Exclui os ids de dataset/split.csv e os de --excluir. Grava a lista (id,pasta) e os links.
  python src/amostra_m3.py                                       # teste  (semente 2026) -> dataset_m3/
  python src/amostra_m3.py --semente 7 --excluir dataset/amostra_m3.csv \
      --saida-lista dataset/ajuste_m3.csv --pasta-links dataset_ajuste_m3   # ajuste
  python src/amostra_m3.py --so-links dataset/amostra_m3.csv --pasta-links dataset_m3   # só recria links
"""
from pathlib import Path
import argparse, csv, random


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dataset', default='dataset')
    ap.add_argument('--por-pasta', type=int, default=50)
    ap.add_argument('--semente', type=int, default=2026)
    ap.add_argument('--saida-lista', default='dataset/amostra_m3.csv')
    ap.add_argument('--pasta-links', default='dataset_m3')
    ap.add_argument('--excluir', nargs='*', default=[], help='CSVs (coluna id) com ids a excluir do sorteio')
    ap.add_argument('--so-links', default=None, help='CSV (coluna id) já existente: só monta os links, sem sortear')
    args = ap.parse_args()

    ds = Path(args.dataset).resolve()
    if args.so_links:
        pasta_de = {f.stem: f.parent.name for f in ds.glob('*/img_*.jpg')}
        with open(args.so_links, encoding='utf-8') as f:
            ids = [r['id'] for r in csv.DictReader(f)]
        faltam = [i for i in ids if i not in pasta_de]
        if faltam:
            raise SystemExit(f'{len(faltam)} ids sem imagem em {ds}: {faltam[:5]}')
        make_links(ds, Path(args.pasta_links), [(i, pasta_de[i]) for i in ids])
        print(f'{len(ids)} links -> {args.pasta_links}/')
        return
    with (ds / 'split.csv').open(encoding='utf-8') as f:
        usados = {r['id'] for r in csv.DictReader(f)}
    for ex in args.excluir:
        with open(ex, encoding='utf-8') as f:
            usados |= {r['id'] for r in csv.DictReader(f)}

    rng = random.Random(args.semente)
    escolhidos = []
    for pasta in sorted(p for p in ds.iterdir() if p.is_dir()):
        ids = sorted(f.stem for f in pasta.glob('img_*.jpg')
                     if f.stem not in usados and f.with_suffix('.txt').exists())
        if len(ids) < args.por_pasta:
            raise SystemExit(f'{pasta.name}: só {len(ids)} imagens disponíveis')
        escolhidos += [(i, pasta.name) for i in sorted(rng.sample(ids, args.por_pasta))]

    with Path(args.saida_lista).open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['id', 'pasta']); w.writerows(escolhidos)

    make_links(ds, Path(args.pasta_links), escolhidos)
    print(f'{len(escolhidos)} imagens ({args.por_pasta} por pasta, semente {args.semente}) -> {args.saida_lista}, {args.pasta_links}/')


def make_links(ds, links, items):
    for sid, pasta in items:
        (links / pasta).mkdir(parents=True, exist_ok=True)
        for ext in ('.jpg', '.txt'):
            dst = links / pasta / f'{sid}{ext}'
            if not dst.exists():
                dst.symlink_to(ds / pasta / f'{sid}{ext}')


if __name__ == '__main__':
    main()
