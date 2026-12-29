"""Put texts of about the same length together, so that little has to be filled up."""

import numpy as np

RERANK_BATCH = 16


def batches(encoded):
    """Places of the texts, in groups of about the same length."""
    by_length = sorted(range(len(encoded)), key=lambda i: len(encoded[i].ids))
    for start in range(0, len(by_length), RERANK_BATCH):
        yield by_length[start : start + RERANK_BATCH]


def feed(encoded, batch, inputs):
    """What the model reads for one batch. inputs: the names of what it wants."""
    width = max(len(encoded[i].ids) for i in batch)
    ids, mask = np.zeros((len(batch), width), np.int64), np.zeros((len(batch), width), np.int64)
    for row, i in enumerate(batch):
        size = len(encoded[i].ids)
        ids[row, :size], mask[row, :size] = encoded[i].ids, 1
    wanted = {"input_ids": ids, "attention_mask": mask}
    return {**wanted, "token_type_ids": np.zeros_like(ids)} if "token_type_ids" in inputs else wanted
