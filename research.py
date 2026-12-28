"""Source-scoped retrieval. No network, database writes or automatic downloads."""

import os
import threading
from weakref import WeakKeyDictionary

import numpy as np

from engine import has_detail, reference, search, terms
from model_files import checked, ENCODER, TOKENIZER
from generation import Drafter

DENSE_LIMIT = 384
SEMANTIC_FLOOR = 0.51


class MiniLM:
    """CPU ONNX sentence embeddings, attention-masked mean pooling and cosine similarity."""

    def __init__(self):
        weights, tokenizer = checked(ENCODER), checked(TOKENIZER)
        os.environ["ORT_DISABLE_TELEMETRY"] = "1"
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        import onnxruntime as ort
        ort.disable_telemetry_events()
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.model = ort.InferenceSession(str(weights), sess_options=options,
                                          providers=["CPUExecutionProvider"])

    def encode(self, texts):
        batches = []
        for start in range(0, len(texts), 16):
            tokens = self.tokenizer.encode_batch(texts[start:start + 16])
            mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
            states = self.model.run(["last_hidden_state"], {
                "input_ids": np.asarray([t.ids for t in tokens], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.asarray([t.type_ids for t in tokens], dtype=np.int64),
            })[0]
            pooled = (states * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            batches.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
        return np.concatenate(batches).astype(np.float32)


def location(item):
    return item["doc"], item["page"], item["position"]


def choose(rows, lexical, similarities, question):
    """Combine ranks without treating either signal as a probability of correctness."""
    sparse = {location(h): h for h in lexical["hits"]}
    ranked = []
    peak = float(max(similarities)) if similarities is not None else 0
    for pos, row in enumerate(rows):
        target = (row.doc, row.page, row.position)
        hit = sparse.get(target)
        supported = bool(hit and hit["supported"])
        cosine = float(similarities[pos]) if similarities is not None else None
        if cosine is not None and peak >= SEMANTIC_FLOOR:
            # A shared generic verb should not outrank a much closer subject match.
            if cosine < peak - 0.12 and cosine < SEMANTIC_FLOOR:
                continue
        if not supported and (peak < SEMANTIC_FLOOR or cosine < 0.48):
            continue
        ref = reference(row, question)
        if not supported and not has_detail(question, row.text):
            continue
        # A semantic-only match may span multiple sentences. Cite the entire passage.
        if not supported:
            ref["quote"] = row.text
        ref.pop("text")
        ref["cosine"] = None if cosine is None else round(cosine, 4)
        ref["method"] = "keyword" if supported else "semantic"
        score = (0.15 * hit["score"] if supported else 0) + (cosine or 0)
        ranked.append((score, ref))
    ranked.sort(key=lambda pair: -pair[0])
    # Show more than one source when available, retaining the leading result.
    selected, deferred, seen = [], [], set()
    for _, ref in ranked:
        (deferred if ref["doc"] in seen else selected).append(ref)
        seen.add(ref["doc"])
    return [dict(r, id=f"S{i}") for i, r in enumerate((selected + deferred)[:4], 1)]


class Research:
    def __init__(self):
        self.lock = threading.Lock()
        self.encoder = None
        self.drafter = Drafter()
        self.cache = WeakKeyDictionary()

    def similarities(self, index, rows, question):
        if self.encoder is None:
            self.encoder = MiniLM()
        vectors = self.cache.setdefault(index, {})
        unseen = [p for p in rows if p not in vectors]
        if unseen:
            vectors.update(zip(unseen, self.encoder.encode([p.text for p in unseen]), strict=True))
        return np.stack([vectors[p] for p in rows]) @ self.encoder.encode([question])[0]

    def retrieve(self, index, model, question, doc="", previous=""):
        question = question.strip()
        if not question:
            raise ValueError("Enter a question.")
        query = (previous.strip() + " " + question).strip()
        scoped = [p for p in index.rows if not doc or p.doc == doc]
        result = dict(sources=[], retrieval="keyword", total=len(scoped), embedded=0, notice="")
        if not scoped or not terms(query):
            return result
        lexical = search(index, query, model, {doc} if doc else None, limit=12)
        rows = scoped
        if len(rows) > DENSE_LIMIT:
            # Limit cold-start work even when the workspace has thousands of pages.
            first = {location(h) for h in lexical["hits"]}
            words = set(terms(query))
            rows = sorted(rows, key=lambda p: ((p.doc, p.page, p.position) in first,
                                                len(words.intersection(terms(p.text)))), reverse=True)[:DENSE_LIMIT]
        sims = None
        try:
            sims = self.similarities(index, rows, query)
            result.update(retrieval="hybrid", embedded=len(rows))
        except Exception:  # Native ONNX/tokenizer errors also leave the ordinary ranker usable.
            result["notice"] = "Semantic model unavailable. Using the local keyword ranker."
        result["sources"] = choose(rows, lexical, sims, query)
        return result

    def ask(self, store, question, sample, doc="", previous="", draft=True):
        if not self.lock.acquire(blocking=False):
            raise ValueError("Another research query is running. Try again when it finishes.")
        try:
            with store.lock:
                docs, index = store.collection(sample)
                if doc and doc not in docs:
                    raise ValueError("Choose a document in this library.")
                model = store.model
            result = self.retrieve(index, model, question, doc, previous)
            result.update(self.drafter.answer(result["sources"], question, previous, draft))
            with store.lock:
                if index is not store.collection(sample)[1]:
                    raise ValueError("The library changed during search. Ask again.")
                for ref in result["sources"]:
                    ref["ocr"] = ref["page"] in store.ledger.metadata(ref["doc"])["ocr_pages"]
            return result
        finally:
            self.lock.release()
