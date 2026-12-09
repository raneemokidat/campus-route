from training.promote import decide

CHAMPION = {
    "macro_f1": 0.78,
    "per_class_f1": {"finance": 0.8, "housing": 0.8, "it_support": 0.8},
}


def candidate(macro_f1, weakest=0.8):
    return {
        "macro_f1": macro_f1,
        "per_class_f1": {"finance": 0.8, "housing": 0.8, "it_support": weakest},
    }


def test_worse_model_is_rejected():
    decision, _ = decide(candidate(0.70), CHAMPION)
    assert decision == "REJECTED"


def test_weak_department_is_rejected_even_if_macro_f1_is_better():
    decision, reason = decide(candidate(0.90, weakest=0.3), CHAMPION)
    assert decision == "REJECTED"
    assert "it_support" in reason


def test_same_model_is_kept():
    # retraining on the same data must not block the CI
    decision, _ = decide(candidate(0.78), CHAMPION)
    assert decision == "KEPT"


def test_better_model_is_promoted():
    decision, _ = decide(candidate(0.80), CHAMPION)
    assert decision == "PROMOTED"
