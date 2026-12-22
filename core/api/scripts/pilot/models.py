"""Local CPU inference, isolated from the deployed search and AI providers."""
import hashlib
import json
import secrets
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

E5 = "multilingual-e5-small"
MT = "opus-mt-en-ru"
E5_VOCAB_SHA256 = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
FILES = {
    E5: {
        "tokenizer.json": E5_VOCAB_SHA256,
        "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    },
    MT: {
        "source.spm": "16bebef1389a0b8ab452772c4e35b9e605e5713f8ac7baa71ca701394eaa086d",
        "target.spm": "745998e51ba5b058e38b7ac7765c25c43ed5c1c39cc92b27163b9b2e323c9d7c",
        "vocab.json": "5cf0d95d930d8d3e783c9e2f46a72f08b43a18060dab4ddefbcb66a733efedcb",
        "config.json": "db16bf0ea7bac239273214c3b9ab44577884227371a9a25e0191b7baf8d6f167",
        "onnx/encoder_model_quantized.onnx": "97f28d8295d231b7da721ded06fa8c034787df2122cd8f85b904abdc4d15bd53",
        "onnx/decoder_model_quantized.onnx": "7e4e602c31130176b086cd4bf31d6d08d44a6a367617e910870e0ea3e5408574",
    },
}


def prepare(root: Path, name: str, download=False) -> Path:
    folder = root / name
    for filename, expected in FILES[name].items():
        path = folder / filename
        if download and not path.exists():
            url = f"https://huggingface.co/Xenova/{name}/resolve/main/{filename}"
            data = httpx.get(url, follow_redirects=True, timeout=120).raise_for_status().content
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"Unexpected model revision: {filename}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(data)
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Model checksum mismatch: {path}")
    return folder


def session(path):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def translator(root):
    """Greedy Marian decoding for short English sentences."""
    import numpy as np
    import sentencepiece as sp

    folder = prepare(root, MT)
    source = sp.SentencePieceProcessor(model_file=str(folder / "source.spm"))
    target = sp.SentencePieceProcessor(model_file=str(folder / "target.spm"))
    vocab = json.loads((folder / "vocab.json").read_text("utf-8"))
    config = json.loads((folder / "config.json").read_text("utf-8"))
    pieces = {v: k for k, v in vocab.items()}
    encoder = session(folder / "onnx/encoder_model_quantized.onnx")
    decoder = session(folder / "onnx/decoder_model_quantized.onnx")

    def translate(text):
        ids = [vocab.get(piece, vocab["<unk>"]) for piece in source.encode(text, out_type=str)]
        if not 0 < len(ids) <= 128:
            raise ValueError("Expected a short sentence")
        tokens = np.array([ids + [config["eos_token_id"]]], dtype=np.int64)
        mask = np.ones_like(tokens)
        hidden = encoder.run(None, {"input_ids": tokens, "attention_mask": mask})[0]
        output = [config["decoder_start_token_id"]]
        for _ in range(160):
            logits = decoder.run(
                ["logits"],
                {
                    "input_ids": np.array([output], dtype=np.int64),
                    "encoder_attention_mask": mask,
                    "encoder_hidden_states": hidden,
                },
            )[0]
            token = int(logits[0, -1].argmax())
            if token == config["eos_token_id"]:
                return target.decode([pieces[i] for i in output[1:]])
            output.append(token)
        raise RuntimeError("Translation did not finish")

    return translate


@contextmanager
def embeddings(root, queries):
    """Temporary OpenAI-compatible endpoint for the isolated Meili container."""
    import numpy as np
    from tokenizers import Tokenizer

    folder = prepare(root, E5)
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    model = session(folder / "onnx/model_quantized.onnx")
    key = secrets.token_hex(32)

    class Endpoint(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != "/embeddings" or self.headers.get("Authorization") != "Bearer " + key:
                return self.send_error(403)
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 32768:
                return self.send_error(400)
            text = json.loads(self.rfile.read(size))["input"]
            prefix = "query: " if text in queries else "passage: "
            tokens = np.array([tokenizer.encode(prefix + text).ids], dtype=np.int64)
            hidden = model.run(
                None,
                {
                    "input_ids": tokens,
                    "attention_mask": np.ones_like(tokens),
                    "token_type_ids": np.zeros_like(tokens),
                },
            )[0]
            vec = hidden.mean(axis=1)[0]
            result = json.dumps(
                {"data": [{"embedding": (vec / np.linalg.norm(vec)).tolist()}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(result)))
            self.end_headers()
            self.wfile.write(result)

    with ThreadingHTTPServer(("0.0.0.0", 0), Endpoint) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://host.docker.internal:{server.server_port}", key
        finally:
            server.shutdown()
            thread.join()
