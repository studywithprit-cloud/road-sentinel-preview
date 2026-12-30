from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
import main


class UploadTests(TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        main.processed.clear()

    def upload(self, data=b"sample", mime="video/mp4"):
        return self.client.post("/upload-video", files={"file": ("sample.mp4", data, mime)})

    @patch.object(main, "analyze")
    def test_limits(self, analyze):
        self.assertEqual(self.upload(mime="text/plain").status_code, 415)
        self.assertEqual(self.upload(b"").status_code, 400)
        with patch.object(main, "MAX_BYTES", 2):
            self.assertEqual(self.upload().status_code, 413)
        analyze.assert_not_called()

    @patch.object(main, "analyze")
    def test_cleanup_and_latest_report(self, analyze):
        item = dict(plate="UNKNOWN", speed=20, flags=[], risk={"level":"Low"})
        analyze.side_effect = [ValueError(), [item], []]
        self.assertEqual(self.upload().status_code, 422)
        self.assertFalse(Path(analyze.call_args.args[0]).exists())
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.client.get("/risk-reports").json()["total"], 1)
        self.assertEqual(self.client.get("/analytics").json()["top_plates"], [])
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.client.get("/risk-reports").json()["total"], 0)

    @patch.object(main, "analyze")
    def test_private_report(self, analyze):
        analyze.return_value = [dict(plate="TEST", speed=10, flags=[], risk={"level":"Low"})]
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.client.get("/analytics").json()["top_plates"], ["TEST"])
        other = TestClient(main.app)
        self.assertEqual(other.get("/analytics").json()["top_plates"], [])
        self.assertEqual(other.get("/risk-reports").json()["total"], 0)
        with patch.object(main, "expires", 0):
            self.assertEqual(self.client.get("/risk-reports").json()["total"], 0)

    def test_empty_distribution(self):
        result = self.client.get("/analytics").json()
        self.assertEqual(sum(result["risk_distribution"].values()), 0)
        self.assertEqual(result["top_plates"], [])

    def test_failed_decode_clears_previous_report(self):
        main.processed.append(dict(plate="UNKNOWN", risk={"level": "Low"}))
        with patch.object(main, "analyze", side_effect=ValueError()):
            self.assertEqual(self.upload().status_code, 422)
        self.assertEqual(main.processed, [])

    def test_real_mp4_and_missing_checkpoint(self):
        from unittest.mock import Mock
        import cv2
        import numpy as np
        import tempfile
        import utils
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.mp4"
            video = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25, (96, 64))
            self.assertTrue(video.isOpened())
            for _ in range(6):
                video.write(np.zeros((64, 96, 3), dtype=np.uint8))
            video.release()
            data = path.read_bytes()
            utils.load_models.cache_clear()
            with patch.dict("os.environ", {"ROAD_MODEL_PATH": str(path.with_suffix(".missing"))}):
                self.assertEqual(self.upload(data).status_code, 503)
            with patch.object(utils, "load_models") as models:
                model, reader = models.return_value = (Mock(), Mock())
                model.return_value = [SimpleNamespace(boxes=[])]
                self.assertEqual(self.upload(data).json(), {"results": []})
                self.assertEqual(model.call_count, 2)
                reader.readtext.assert_not_called()
            self.assertEqual(self.upload(b"broken").status_code, 422)

    def test_sample_without_weights(self):
        response = self.client.post("/sample")
        self.assertEqual(len(response.json()["results"]), 3)
        self.assertEqual(self.client.get("/risk-reports").json()["violators"], 1)
        self.assertEqual(TestClient(main.app).get("/risk-reports").json()["total"], 0)
