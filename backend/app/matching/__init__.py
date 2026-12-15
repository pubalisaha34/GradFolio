"""Module 7: job matching (DFD process 6.0, steps 6.3 to 6.6).

    taxonomy.py   skill matching through the skill taxonomy: matched, partial, missing
    semantic.py   meaning-similarity (Sentence Transformers all-MiniLM-L6-v2 + cosine), with a fallback
    engine.py     the weighted Job Match Score and its explanation
    match_weights.json, skill_families.json   the tunable data (no code change needed)

The eligibility gate (6.2) is in app/services/eligibility.py and the database side
(building the inputs, storing results) in app/services/matching.py.
"""
