"""
Run ONCE while you have internet:   python download_models.py
It saves the offline speech model into ./models. After that, no internet is needed.
The local llama.cpp model is separate: run python download_llm.py to download it.
"""
from src.config import STT_MODEL_NAME
from faster_whisper import WhisperModel

name = STT_MODEL_NAME

print(f"Downloading speech model '{name}' into ./models ...")
WhisperModel(name, device="cpu", compute_type="int8", download_root="./models")
print("Done. Speech model saved. If needed, download the language model with:  python download_llm.py")
