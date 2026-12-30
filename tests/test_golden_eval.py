from app.model import RouterModel
from evaluation.evaluate_golden import evaluate_predictions, load_cases
from training.train import load_data


def test_golden_set_has_balanced_examples(trained_model):
    cases = load_cases("evaluation/golden_set.jsonl")
    router = RouterModel(str(trained_model["path"]), confidence_threshold=0.35)
    router.load()
    predictions = [router.predict(case["text"]) for case in cases]

    result = evaluate_predictions(cases, predictions)

    assert result["sample_count"] == 24
    assert all(value["support"] == 4 for value in result["per_department"].values())
    assert result["passed"] is True


def test_golden_text_is_not_copied_from_training_data():
    cases = load_cases("evaluation/golden_set.jsonl")
    training_text = set(load_data("data/messages.csv")["text"])

    assert not training_text.intersection(case["text"] for case in cases)


def test_golden_gate_rejects_predictions_below_recall_threshold():
    cases = load_cases("evaluation/golden_set.jsonl")
    predictions = [
        {"department": "finance", "confidence": 0.9}
        for _ in cases
    ]

    result = evaluate_predictions(cases, predictions)

    assert result["passed"] is False
    assert result["checks"]["department_recall"] is False
    assert len(result["failures"]) == len(cases) - 4
