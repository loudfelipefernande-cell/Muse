import tempfile
import unittest
from pathlib import Path
import wave

import numpy as np

from PIL import Image

from muse_video.cidade import Cidade
from muse_video.personagem import Personagem
from muse_video.render3d import Cenario
from muse_video.roteiro import criar_roteiro
from muse_video.objetos import Objeto
from muse_video.montagem import criar_trilha_original


class MuseVideoTests(unittest.TestCase):
    def test_face_and_city_render_to_a_real_frame(self):
        scene = Cenario(width=288, height=512, supersample=1)
        city = Cidade()
        self.assertTrue(city.garantir({"escola", "sorveteria", "casa_vovo", "telao"}))
        city.desenhar(scene, 0)
        actor = Personagem("Leo")
        actor.desenhar(scene, actor.estado(0), 0)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "frame.png"
            scene.finish().save(path)
            image = Image.open(path)
            self.assertEqual(image.size, (288, 512))
            self.assertGreater(len(image.getcolors(288*512) or []), 20)

    def test_story_ends_with_the_required_site_promo(self):
        lines = criar_roteiro()
        self.assertEqual(lines[-1].texto, "Se vocês querem aprender a fazer esses vídeos, tá tudo na bio.")
        self.assertTrue(any("Subindo" in line.texto for line in lines))
        self.assertTrue(any("chave" in line.texto.lower() for line in lines))
        self.assertTrue(any("Curta e siga pra parte 2" in line.texto for line in lines))
        self.assertEqual(len({line.voz for line in lines if line.personagem in ("Leo", "Mia", "Vovó")}), 3)

    def test_object_motion_uses_smooth_interpolation(self):
        obj = Objeto("bola", 0, 0)
        obj.em("voo", 1, 3)
        self.assertEqual(obj.posicao(1), (0, 0))
        end = obj.posicao(3)
        self.assertAlmostEqual(end[0], 0.5)
        self.assertAlmostEqual(end[1], 0.0)
        self.assertGreater(obj.posicao(2)[1], 0)

    def test_original_music_is_not_silent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "music.wav"
            criar_trilha_original(path, 1.0)
            with wave.open(str(path), "rb") as audio:
                samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
            self.assertGreater(int(np.max(np.abs(samples))), 500)


if __name__ == "__main__":
    unittest.main()
