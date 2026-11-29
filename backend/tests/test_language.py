from copilot.language import detect, is_reachable


def test_fluent_german_is_c1():
    r = detect("You have fluent German and English skills.")
    assert r.required == "C1" and not r.nice_to_have


def test_explicit_level():
    assert detect("German language skills at C1 level are required.").required == "C1"
    assert detect("Deutschkenntnisse mindestens B2").required == "B2"


def test_german_phrases():
    assert detect("Sehr gute Deutsch- und Englischkenntnisse").required == "C1"
    assert detect("Verhandlungssichere Deutschkenntnisse").required == "C1"
    assert detect("Gute Deutschkenntnisse in Wort und Schrift").required == "B2"
    assert detect("Deutsch als Muttersprache").required == "C2"


def test_german_as_a_plus_is_not_required():
    r = detect("Fluent English required. German is a plus.")
    assert r.required is None and r.nice_to_have


def test_plus_does_not_hide_a_hard_requirement():
    r = detect("Very good German (C1) required. Knowledge of French is a plus. German is a plus too.")
    assert r.required == "C1"


def test_german_ad_without_level_assumes_b2():
    r = detect("Wir suchen dich für unser Team. Deine Aufgaben sind die Entwicklung und der Test von Software.")
    assert r.ad_language == "de" and r.required == "B2"


def test_english_ad_without_german():
    r = detect("We are looking for a working student with Python and Linux experience.")
    assert r.required is None and r.ad_language == "en"


def test_reachable():
    assert is_reachable(None, "A2")
    assert is_reachable("A2", "B1")
    assert not is_reachable("C1", "A2")
    assert not is_reachable("B2", None)
