import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import GenerationError, generate_video


class VideoEngineTests(unittest.TestCase):
    def test_wan_failure_never_falls_back_to_camera_effect(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch("engine.generate_wan_video", side_effect=GenerationError("CUDA ausente")),
                patch("engine.generate_motion_video") as camera_effect,
                patch.dict("os.environ", {}, clear=True),
            ):
                with self.assertRaisesRegex(GenerationError, "CUDA ausente"):
                    generate_video(
                        image_path=Path(temp_dir) / "photo.jpg",
                        prompt="movimento natural",
                        engine="wan",
                        motion="cinematic",
                        duration=5,
                        fps=24,
                        width=720,
                        height=1280,
                        job_id="12345678abcdef",
                        output_dir=Path(temp_dir),
                        driving_video=None,
                    )

                camera_effect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
