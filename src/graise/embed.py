"""Passage vectors for the vector RAG baseline, cached on disk and resumable."""

import argparse
import hashlib
import time

import numpy as np

from .config import CACHE, EMBED_MODEL, HOME
from .load import Passage, load, passages, sample_pages

PART = 512


def model():
    from fastembed import TextEmbedding

    return TextEmbedding(EMBED_MODEL, cache_dir=str(HOME / "models"))


def vectors(split: str, items: list[Passage]) -> np.ndarray:
    """Unit vectors aligned with items, computing whatever the cache lacks."""
    texts = [p.text for p in items]
    key = hashlib.sha256("\x00".join([EMBED_MODEL, *texts]).encode()).hexdigest()[:16]
    folder = CACHE / f"embed-{split}-{key}"
    done = folder / "all.npy"
    if done.exists():
        return np.load(done)
    folder.mkdir(parents=True, exist_ok=True)
    # Similar lengths together: far less padding, so much faster on a CPU.
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    encoder, start, computed = None, time.time(), 0
    parts = []
    for n, lo in enumerate(range(0, len(order), PART)):
        path = folder / f"part-{n:04d}.npy"
        if not path.exists():
            encoder = encoder or model()
            batch = [texts[i] for i in order[lo : lo + PART]]
            part = np.array(list(encoder.embed(batch, batch_size=8)), dtype=np.float32)
            partial = path.with_suffix(".tmp.npy")
            np.save(partial, part)
            partial.replace(path)
            computed += len(batch)
            rate = computed / (time.time() - start)
            left = (len(order) - lo - len(batch)) / rate / 60
            print(f"{split}: {lo + len(batch)}/{len(order)}  {rate:.1f}/s  about {left:.0f} min left", flush=True)
        parts.append(np.load(path))
    stacked = np.concatenate(parts)
    out = np.empty_like(stacked)
    out[order] = stacked
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    np.save(done.with_suffix(".tmp.npy"), out)
    done.with_suffix(".tmp.npy").replace(done)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--pages", type=int)
    parser.add_argument("--offices", type=int, default=0)
    args = parser.parse_args()
    _, chosen = sample_pages(*load(args.split), args.pages, args.offices)
    print(f"{args.split}: ready, shape {vectors(args.split, passages(chosen)).shape}")
