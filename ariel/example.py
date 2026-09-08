"""Explicit fictional inputs, never represented as responses from an LLM."""


def specification():
    return {
        "type": "rent", "title": "Three roommates in Cambridge", "currency": "USD", "total_rent": 3000,
        "description": "Three fictional roommates share an apartment. Common spaces are identical for everyone.",
        "price_policy": "nonnegative",
        "participants": [
            {"id": "alice", "name": "Alice", "kind": "simulated",
             "persona": "You work from home as a writer. Quiet and natural light matter most. You do not need much storage."},
            {"id": "bob", "name": "Bob", "kind": "simulated",
             "persona": "You are an outgoing graduate student. You value space and storage, and tolerate street noise well."},
            {"id": "claire", "name": "Claire", "kind": "simulated",
             "persona": "You are a nurse working rotating shifts. Quiet and blackout curtains matter; space matters less."},
        ],
        "rooms": [
            {"id": "garden", "name": "Garden room", "description": "Medium size, quiet courtyard, excellent daylight, small closet."},
            {"id": "large", "name": "Large street room", "description": "Largest room, large closet, bright, noticeable street noise."},
            {"id": "quiet", "name": "Quiet interior room", "description": "Smallest room, very quiet, little daylight, blackout curtains."},
        ],
    }


def valuations():
    return {"alice": {"garden": 1400, "large": 950, "quiet": 650},
            "bob": {"garden": 950, "large": 1450, "quiet": 600},
            "claire": {"garden": 1000, "large": 700, "quiet": 1300}}
