#!/usr/bin/env python3
"""Clean-room derivation: recover a SHA-256 block from its final 16 schedule words.

This executes no contributor code. It models the recurrence used by bitcoin_hashes
0.14.101's portable 16-word ring and SHA-NI msg0..msg3 vectors.
"""

import json
import random

MASK = (1 << 32) - 1


def rotr(x, n):
    return ((x >> n) | (x << (32 - n))) & MASK


def small_sigma0(x):
    return rotr(x, 7) ^ rotr(x, 18) ^ (x >> 3)


def small_sigma1(x):
    return rotr(x, 17) ^ rotr(x, 19) ^ (x >> 10)


def expand(block_words):
    w = list(block_words)
    for t in range(16, 64):
        value = (w[t - 16] + small_sigma0(w[t - 15]) + w[t - 7] + small_sigma1(w[t - 2])) & MASK
        w.append(value)
    return w


def recover(final_words):
    w = [None] * 64
    w[48:64] = final_words
    for t in range(63, 15, -1):
        w[t - 16] = (w[t] - small_sigma0(w[t - 15]) - w[t - 7] - small_sigma1(w[t - 2])) & MASK
    return w[:16]


def words(block):
    return [int.from_bytes(block[i:i + 4], "big") for i in range(0, 64, 4)]


def main():
    rng = random.Random(0x534852494e4353)
    checked = 0
    example = None
    for domain, tail in (("sl", 0x00), ("sf", 0xFF)):
        for _ in range(128):
            key = bytes(rng.randrange(256) for _ in range(16)) + bytes([tail]) * 48
            for pad in (0x36, 0x5C):
                block = bytes(byte ^ pad for byte in key)
                original = words(block)
                schedule = expand(original)

                # Portable ring after round 63.
                ring = [schedule[48 + i] for i in range(16)]
                assert recover(ring) == original

                # SHA-NI msg0, msg1, msg2, msg3 after rounds 48--51,
                # 52--55, 56--59 and 60--63 respectively.
                vectors = [schedule[48 + 4 * i:52 + 4 * i] for i in range(4)]
                assert recover([word for vector in vectors for word in vector]) == original
                checked += 1
                if example is None:
                    example = {
                        "domain": domain,
                        "pad": hex(pad),
                        "original_block_hex": block.hex(),
                        "final_16_schedule_words_hex": [f"{word:08x}" for word in ring],
                        "recovered_block_hex": bytes().join(word.to_bytes(4, "big") for word in recover(ring)).hex(),
                    }
    result = {
        "model": "bitcoin_hashes 0.14.101 portable ring and SHA-NI msg0..msg3",
        "cases_checked": checked,
        "failures": 0,
        "example": example,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
