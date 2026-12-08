from hypothesis import settings

# A per-example time limit fails on a busy machine, not on a wrong answer.
settings.register_profile("gauge", deadline=None)
settings.load_profile("gauge")
