import os
import tempfile

# main.py import edilmeden önce: geçici veri klasörü ve hızlı mock hat.
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="prosicht-test-"))
os.environ.setdefault("MOCK_STAGE_DELAY", "0")
os.environ.setdefault("PIPELINE_MODE", "mock")
