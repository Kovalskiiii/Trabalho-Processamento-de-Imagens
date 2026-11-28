"""Verificações: entrada, métricas, falhas, casos sintéticos e um caso real (pulado sem o dataset).
Uso: python -m unittest discover -s tests -v
"""
import csv, subprocess, sys, tempfile, unittest
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import pipeline as P  # noqa: E402

REF = ROOT / 'dataset' / 'cars-br' / 'img_000004.jpg'


class TestEntradaEMetricas(unittest.TestCase):
    def test_load_annotation(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'a.txt'
            f.write_text('type: car\nplate: ABC1234\nlayout: Brazilian\ncorners: 1,2 11,2 11,7 1,7\n')
            a = P.load_annotation(f)
        self.assertEqual(a['type'], 'car'); self.assertEqual(a['plate'], 'ABC1234')
        self.assertEqual(a['corners'].shape, (4, 2)); self.assertEqual(a['corners'][2].tolist(), [11, 7])

    def test_iou(self):
        self.assertAlmostEqual(P.iou((0, 0, 10, 10), (0, 0, 10, 10)), 1.0)
        self.assertEqual(P.iou((0, 0, 10, 10), (20, 20, 5, 5)), 0.0)
        self.assertAlmostEqual(P.iou((0, 0, 10, 10), (5, 0, 10, 10)), 50 / 150)

    def test_levenshtein(self):
        self.assertEqual(P.levenshtein('ABC1234', 'ABC1234'), 0)
        self.assertEqual(P.levenshtein('ABC1234', 'ABD1234'), 1)
        self.assertEqual(P.levenshtein('', 'ABC1234'), 7)

    def test_fix_format_corrige_por_posicao(self):
        self.assertEqual(P.fix_format('0YX4758'), 'OYX4758')   # 0 -> O na posição de letra
        self.assertEqual(P.fix_format('MSE9E8I'), 'MSE9E81')   # I -> 1 na posição de dígito
        self.assertEqual(P.fix_format('ABC1D23'), 'ABC1D23')   # posição 5 preservada (Mercosul)
        self.assertEqual(P.fix_format('AB12'), 'AB12')         # tamanho errado: não mexe
        self.assertTrue(P.PLATE_RE.match('ABC1D23') and P.PLATE_RE.match('ABC1234'))

    def test_order_corners(self):
        shuffled = [[10, 5], [0, 0], [0, 5], [10, 0]]
        self.assertEqual(P.order_corners(shuffled).tolist(), [[0, 0], [10, 0], [10, 5], [0, 5]])

    def test_corners_from_box_estende_para_cima_mantendo_a_base(self):
        c, origem = P.corners_from_box((100, 100, 120, 30))
        self.assertEqual(origem, 'caixa_proporcao')
        self.assertAlmostEqual(float(c[2][1]), 130.0)               # base preservada
        self.assertAlmostEqual(float(c[2][1] - c[0][1]), 120 / 3.05, places=3)

    def test_corners_from_box_nao_altera_placa_quase_quadrada(self):
        c, _ = P.corners_from_box((100, 100, 60, 55))
        self.assertEqual(c[0].tolist(), [100, 100])


class TestFalhas(unittest.TestCase):
    def test_imagem_sem_placa_nao_gera_candidatos(self):
        blank = np.full((720, 1280, 3), 128, np.uint8)
        self.assertEqual(P.detect(blank, P.DET_CONFIGS[P.CHAIN_DET]), [])

    def test_segmentacao_de_placa_vazia_nao_encontra_caracteres(self):
        plate = np.full((100, 300, 3), 200, np.uint8)
        self.assertEqual(len(P.segment(plate, 'adaptativo')['chars']), 0)


class TestCasoSintetico(unittest.TestCase):
    def test_ranqueamento_prefere_candidato_com_7_caracteres(self):
        img = np.full((300, 600, 3), 128, np.uint8)
        cv2.rectangle(img, (100, 100), (220, 140), (230, 230, 230), -1)   # placa 120x40 com 7 barras
        for i in range(7):
            cv2.rectangle(img, (106 + i * 16, 110), (114 + i * 16, 136), (20, 20, 20), -1)
        cv2.rectangle(img, (350, 100), (470, 140), (230, 230, 230), -1)   # retângulo claro sem caracteres
        self.assertGreater(P.candidate_score(img, (100, 100, 120, 40)), P.candidate_score(img, (350, 100, 120, 40)))

    def test_sete_caracteres_sinteticos(self):
        plate = np.full((100, 300, 3), 220, np.uint8)
        for i in range(7):  # 7 barras escuras de 14x50 px
            x = 20 + i * 38
            cv2.rectangle(plate, (x, 25), (x + 13, 75), (20, 20, 20), -1)
        for m in ('fixo', 'otsu', 'adaptativo'):
            seg = P.segment(plate, m)
            self.assertEqual(len(seg['chars']), 7, m)
            self.assertEqual(P.structure_ok(seg), 1, m)

    def test_retificacao_tamanho_por_proporcao(self):
        img = np.zeros((200, 400, 3), np.uint8)
        um = np.array([[10, 10], [130, 10], [130, 50], [10, 50]], np.float32)       # 120x40 -> 1 linha
        dois = np.array([[10, 10], [70, 10], [70, 60], [10, 60]], np.float32)       # 60x50  -> 2 linhas
        self.assertEqual(P.rectify(img, um).shape[:2], (100, 300))
        self.assertEqual(P.rectify(img, dois).shape[:2], (170, 200))


@unittest.skipUnless(REF.exists(), 'dataset não presente (não versionado): ver dataset/README.md')
class TestCasoDeReferencia(unittest.TestCase):

    def test_deteccao_e_segmentacao(self):
        img = cv2.imread(str(REF)); ann = P.load_annotation(REF.with_suffix('.txt'))
        gt = cv2.boundingRect(ann['corners'].astype(np.int32))
        cands = P.detect(img, P.DET_CONFIGS[P.CHAIN_DET])
        self.assertTrue(cands); self.assertGreaterEqual(P.iou(cands[0], gt), 0.5)
        corners, _ = P.estimate_corners(img, cands[0])
        self.assertLess(float(np.linalg.norm(corners - ann['corners'], axis=1).mean()), 10.0)
        self.assertEqual(len(P.segment(P.rectify(img, ann['corners']), 'adaptativo')['chars']), 7)

    def test_pipeline_ponta_a_ponta_em_amostra_minima(self):
        with tempfile.TemporaryDirectory() as d:
            ds = Path(d) / 'dataset' / 'cars-br'; ds.mkdir(parents=True)
            for ext in ('.jpg', '.txt'):
                (ds / ('img_000004' + ext)).write_bytes(REF.with_suffix(ext).read_bytes())
            out = Path(d) / 'out'
            subprocess.run([sys.executable, str(ROOT / 'src' / 'pipeline.py'), '--dataset', str(ds.parent),
                            '--output', str(out)], check=True, capture_output=True)
            with (out / 'quadro_por_imagem.csv').open(encoding='utf-8') as fh:
                rows = list(csv.DictReader(fh))
        self.assertEqual({r['cadeia'] for r in rows}, {'oraculo', 'automatica'})
        self.assertTrue(all(r['localizada'] == '1' for r in rows))
        self.assertTrue(all(r['estrutura_ok'] == '1' for r in rows))


if __name__ == '__main__':
    unittest.main()
