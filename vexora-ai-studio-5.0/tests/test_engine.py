"""Testes do motor VEXORA 5.0 (unittest, só stdlib).

Rodar na pasta do projeto:  python -m unittest discover -s tests -v
Os testes usam uma config temporária apontando para pastas inexistentes:
nenhum modelo é simulado e nenhuma geração de IA é fingida.
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))

import vexora_engine as engine  # noqa: E402
from adapters import (hunyuan, kaggle_backend, kaggle_ltx,
                      kaggle_wan, ltx_video, wan22)  # noqa: E402
from unittest import mock  # noqa: E402


def temp_config(tmp):
    cfg = {
        "engine": {"host": "127.0.0.1", "port": 0,
                   "outputs_dir": os.path.join(tmp, "outputs")},
        "models": {
            "wan22": {"label": "Wan 2.2 TI2V-5B", "python": sys.executable,
                      "repo_dir": os.path.join(tmp, "sem-wan"),
                      "weights_dir": os.path.join(tmp, "sem-pesos-wan"),
                      "task": "ti2v-5B", "min_vram_gb": 24,
                      "modes": ["text", "image"],
                      "extra_args": ["--offload_model", "True",
                                     "--convert_model_dtype", "--t5_cpu"]},
            "ltx": {"label": "LTX-Video 2B", "python": sys.executable,
                    "weights_dir": os.path.join(tmp, "sem-pesos-ltx"),
                    "min_vram_gb": 8, "modes": ["text", "image"],
                    "extra_args": []},
            "ltx_kaggle": {"label": "LTX-Video 2B (Kaggle GPU grátis)",
                           "backend": "kaggle", "python": sys.executable,
                           "min_vram_gb": 0, "modes": ["text", "image"],
                           "extra_args": []},
            "wan_kaggle": {"label": "Wan 2.2 TI2V-5B (Kaggle GPU grátis)",
                           "backend": "kaggle", "python": sys.executable,
                           "min_vram_gb": 0, "modes": ["text", "image"],
                           "extra_args": []},
            "hunyuan": {"label": "HunyuanVideo", "python": sys.executable,
                        "repo_dir": os.path.join(tmp, "sem-hunyuan"),
                        "weights_dir": os.path.join(tmp, "sem-ckpts"),
                        "min_vram_gb": 45, "modes": ["text"],
                        "infer_steps": 50,
                        "extra_args": ["--flow-reverse", "--use-cpu-offload"]},
        },
    }
    path = os.path.join(tmp, "models.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    os.environ["VEXORA_MODELS_JSON"] = path
    for var in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME"):
        os.environ.pop(var, None)
    os.environ["VEXORA_KAGGLE_HELPER"] = os.path.join(tmp, "sem-helper.py")
    return engine.load_config()


class DetectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)

    def test_modelos_nao_instalados_reportam_o_que_falta(self):
        status = engine.full_status(self.cfg)
        for key in ("wan22", "ltx", "hunyuan"):
            model = status["models"][key]
            self.assertFalse(model["ready"], key)
            self.assertTrue(model["missing"], key)
        joined = " ".join(status["models"]["wan22"]["missing"])
        self.assertIn("repositório oficial não clonado", joined)
        self.assertIn("pesos do modelo não encontrados", joined)

    def test_gpu_detectada_de_verdade(self):
        gpu = engine.detect_gpu()
        self.assertIn("present", gpu)
        if not gpu["present"]:
            self.assertIsNone(gpu["vram_gb"])


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)

    def test_request_valida(self):
        req, err = engine.validate_request(
            {"model": "wan22", "mode": "text", "prompt": "um robô",
             "format": "9:16", "duration": 5}, self.cfg)
        self.assertIsNone(err)
        self.assertEqual(req["model"], "wan22")

    def test_erros_de_validacao(self):
        casos = [
            {"model": "inexistente", "mode": "text", "prompt": "x"},
            {"model": "wan22", "mode": "text", "prompt": "  "},
            {"model": "wan22", "mode": "text", "prompt": "x", "format": "4:3"},
            {"model": "wan22", "mode": "text", "prompt": "x", "duration": 99},
            {"model": "ltx", "mode": "image", "prompt": "x"},
            {"model": "hunyuan", "mode": "image", "prompt": "x",
             "image": "data:image/png;base64,iVBORw0KGgo="},
        ]
        for data in casos:
            req, err = engine.validate_request(data, self.cfg)
            self.assertIsNone(req, data)
            self.assertTrue(err, data)


class AdapterCommandTest(unittest.TestCase):
    """Confere os comandos oficiais montados (sem executar modelo nenhum)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)

    def test_wan22_comando_oficial(self):
        req = {"model": "wan22", "mode": "image", "prompt": "gato",
               "format": "9:16", "duration": 5}
        cmd, cwd, expected = wan22.build_command(
            self.cfg["models"]["wan22"], req, "/tmp/saida.mp4",
            "/tmp/foto.png", ROOT)
        joined = " ".join(cmd)
        self.assertIn("generate.py", joined)
        self.assertIn("--task ti2v-5B", joined)
        self.assertIn("--size 704*1280", joined)
        self.assertIn("--image /tmp/foto.png", joined)
        self.assertIn("--offload_model True", joined)
        self.assertEqual(expected, ("file", "/tmp/saida.mp4"))

    def test_ltx_comando(self):
        req = {"model": "ltx", "mode": "text", "prompt": "mar",
               "format": "16:9", "duration": 4}
        cmd, cwd, expected = ltx_video.build_command(
            self.cfg["models"]["ltx"], req, "/tmp/saida.mp4", None, ROOT)
        joined = " ".join(cmd)
        self.assertIn("ltx_video.py", joined)
        self.assertIn("--mode text", joined)

    def test_hunyuan_comando_oficial(self):
        req = {"model": "hunyuan", "mode": "text", "prompt": "cidade",
               "format": "9:16", "duration": 5}
        out = os.path.join(self.tmp, "saida.mp4")
        cmd, cwd, expected = hunyuan.build_command(
            self.cfg["models"]["hunyuan"], req, out, None, ROOT)
        joined = " ".join(cmd)
        self.assertIn("sample_video.py", joined)
        self.assertIn("--video-size 720 1280", joined)
        self.assertIn("--video-length 129", joined)
        self.assertIn("--flow-reverse", joined)
        self.assertEqual(expected[0], "newest_in")


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)
        self.server = engine.make_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def _get(self, path):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return r.status, json.loads(r.read())

    def test_status(self):
        code, data = self._get("/status")
        self.assertEqual(code, 200)
        self.assertEqual(data["engine"], "VEXORA AI STUDIO 5.0")
        self.assertFalse(data["models"]["wan22"]["ready"])

    def test_generate_sem_modelo_recusa_sem_simular(self):
        body = json.dumps({"model": "wan22", "mode": "text",
                           "prompt": "um robô", "format": "9:16",
                           "duration": 5}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/generate", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=10)
        self.assertEqual(ctx.exception.code, 409)
        data = json.loads(ctx.exception.read())
        self.assertTrue(data["missing"])
        # nada foi gerado nem job criado
        self.assertEqual(engine.running_job(), None)
        outputs = os.path.join(self.tmp, "outputs")
        mp4s = []
        if os.path.isdir(outputs):
            mp4s = [f for f in os.listdir(outputs) if f.endswith(".mp4")]
        self.assertEqual(mp4s, [])

    def test_job_inexistente_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/jobs/000000000000")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()


class KaggleAdapterTest(unittest.TestCase):
    """Backend Kaggle sem rede: mock da API, nada é gerado de verdade aqui."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)

    def test_sem_conexao_reporta_o_que_falta(self):
        with mock.patch.object(kaggle_backend, "read_local_config",
                               return_value={}):
            st = engine.model_status("ltx_kaggle", self.cfg,
                                     engine.detect_gpu())
        self.assertFalse(st["ready"])
        self.assertEqual(st["backend"], "kaggle")
        self.assertTrue(any("Conectar Kaggle" in m for m in st["missing"]))

    def test_com_token_env_fica_pronto_sem_expor_token(self):
        os.environ["KAGGLE_USERNAME"] = "usuario_teste"
        os.environ["KAGGLE_API_TOKEN"] = "KGAT_segredo"
        try:
            st = engine.model_status("ltx_kaggle", self.cfg,
                                     engine.detect_gpu())
        finally:
            os.environ.pop("KAGGLE_API_TOKEN", None)
            os.environ.pop("KAGGLE_USERNAME", None)
        self.assertTrue(st["ready"])
        self.assertNotIn("KGAT_segredo", json.dumps(st))

    def test_kernel_script_ltx(self):
        script = kaggle_ltx.kernel_script("um gato astronauta", "text",
                                           "9:16", 3)
        self.assertIn("Lightricks/LTX-Video", script)
        self.assertIn("LTXPipeline", script)
        self.assertIn("vexora-output.mp4", script)
        self.assertIn('"frames": 73', script)
        script_img = kaggle_ltx.kernel_script("anima", "image", "16:9", 5,
                                              "aGVsbG8=")
        self.assertIn("LTXImageToVideoPipeline", script_img)

    def test_push_payload_privado_gpu_internet(self):
        cred = {"username": "usuario_teste", "token": "x", "helper": ""}
        with mock.patch.object(kaggle_backend, "api",
                               return_value=(200, {"ref": "u/k"})) as api:
            kaggle_backend.push_kernel(cred, "vexora-ltx-abc", "t", "print(1)")
        payload = api.call_args[0][3]
        self.assertTrue(payload["isPrivate"])
        self.assertTrue(payload["enableGpu"])
        self.assertTrue(payload["enableInternet"])
        self.assertEqual(payload["slug"], "usuario_teste/vexora-ltx-abc")

    def test_run_kernel_job_baixa_mp4(self):
        cred = {"username": "usuario_teste", "token": "x", "helper": ""}
        out = os.path.join(self.tmp, "saida.mp4")
        with mock.patch.object(
                kaggle_backend, "push_kernel",
                return_value={"ref": "https://www.kaggle.com/code/"
                                     "usuario_teste/vexora-ltx-abc"}), \
             mock.patch.object(kaggle_backend, "kernel_status",
                               return_value={"status": "complete"}) as st, \
             mock.patch.object(kaggle_backend, "kernel_output",
                               return_value={"files": [{
                                   "fileName": "vexora-output.mp4",
                                   "url": "https://exemplo/v.mp4"}],
                                   "log": ""}), \
             mock.patch.object(kaggle_backend, "download_file",
                               side_effect=lambda u, d: open(d, "wb").write(
                                   b"0123456789") or 10):
            kb_time = kaggle_backend.run_kernel_job(
                cred, "vexora-ltx-abc", "t", "print(1)", out,
                poll_s=0, log=lambda *a, **k: None)
        self.assertTrue(os.path.isfile(out))
        self.assertGreaterEqual(kb_time, 0)
        # slug do status = último segmento do ref (não a URL inteira)
        self.assertEqual(st.call_args[0][1], "vexora-ltx-abc")

    def test_erro_do_kernel_vira_erro_real(self):
        cred = {"username": "usuario_teste", "token": "x", "helper": ""}
        with mock.patch.object(kaggle_backend, "push_kernel",
                               return_value={}), \
             mock.patch.object(kaggle_backend, "kernel_status",
                               return_value={"status": "error",
                                             "failureMessage": "OOM"}), \
             mock.patch.object(kaggle_backend, "kernel_output",
                               return_value={"files": [], "log": "CUDA OOM"}):
            with self.assertRaises(kaggle_backend.KaggleError) as ctx:
                kaggle_backend.run_kernel_job(
                    cred, "k", "t", "s", os.path.join(self.tmp, "x.mp4"),
                    poll_s=0, log=lambda *a, **k: None)
        self.assertIn("OOM", str(ctx.exception))


    def test_wan_kaggle_pronto_e_script_fp16(self):
        os.environ["KAGGLE_USERNAME"] = "usuario_teste"
        os.environ["KAGGLE_API_TOKEN"] = "KGAT_segredo"
        try:
            st = engine.model_status("wan_kaggle", self.cfg,
                                     engine.detect_gpu())
        finally:
            os.environ.pop("KAGGLE_API_TOKEN", None)
            os.environ.pop("KAGGLE_USERNAME", None)
        self.assertTrue(st["ready"])
        self.assertEqual(st["backend"], "kaggle")
        script = kaggle_wan.kernel_script("um gato", "text", "9:16", 5)
        self.assertIn("Wan-AI/Wan2.2-TI2V-5B-Diffusers", script)
        self.assertIn("torch.float16", script)
        self.assertIn("ftfy", script)
        self.assertIn("enable_model_cpu_offload", script)

    def test_hunyuan_status_honesto_sem_gpu_gratis(self):
        st = engine.model_status("hunyuan", self.cfg,
                                 {"present": False, "name": None,
                                  "vram_gb": None, "detail": "sem GPU"})
        self.assertFalse(st["ready"])
        self.assertIn("45GB", st["detail"])
        self.assertIn("15GB", st["detail"])


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = temp_config(self.tmp)
        self.server = engine.make_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def _req(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data,
            headers={"Content-Type": "application/json"}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_connector_manifesto(self):
        code, data = self._req("GET", "/connector")
        self.assertEqual(code, 200)
        self.assertEqual(data["name"], "VEXORA AI STUDIO Connector")
        self.assertEqual(data["version"], "5.0")
        paths = {(e["method"], e["path"]) for e in data["endpoints"]}
        self.assertIn(("POST", "/generate"), paths)
        self.assertIn(("GET", "/jobs/<id>"), paths)
        self.assertIn("ltx_kaggle", data["models"])
        self.assertIn("status", data)

    def test_models_route(self):
        code, data = self._req("GET", "/models")
        self.assertEqual(code, 200)
        self.assertIn("ltx_kaggle", data["models"])

    def test_connect_kaggle_valida_e_nao_devolve_token(self):
        with mock.patch.object(kaggle_backend, "test_token",
                               return_value=(True, "token válido")), \
             mock.patch.object(kaggle_backend, "write_local_config") as w:
            code, data = self._req("POST", "/connect/kaggle",
                                   {"username": "u", "token": "KGAT_x"})
        self.assertEqual(code, 200)
        self.assertTrue(data["connected"])
        self.assertNotIn("KGAT_x", json.dumps(data))
        w.assert_called_once()

    def test_connect_kaggle_token_ruim_401(self):
        with mock.patch.object(kaggle_backend, "test_token",
                               return_value=(False, "recusado")):
            code, data = self._req("POST", "/connect/kaggle",
                                   {"username": "u", "token": "ruim"})
        self.assertEqual(code, 401)
        self.assertFalse(data["connected"])
