import csv
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.agents.agents import ollama_available
from app.config import Settings
from app.db.repository import Repository
from app.graph.workflow import run_review


def normalize(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return normalize(
            value.model_dump(mode="json")
        )

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): normalize(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            normalize(item)
            for item in value
        ]

    if isinstance(value, str):
        return value.strip().casefold()

    return value

def match(
    actual: Any,
    expected: Any,
    tolerance: float = 0.01,
) -> bool:
    actual = normalize(actual)
    expected = normalize(expected)

    if isinstance(actual, dict) and isinstance(expected, dict):
        return all(
            key in actual
            and match(
                actual[key],
                expected_value,
                tolerance,
            )
            for key, expected_value in expected.items()
        )

    if isinstance(actual, (int, float)) and isinstance(
        expected,
        (int, float),
    ):
        return abs(actual - expected) <= (
            tolerance * max(1, abs(expected))
        )

    return actual == expected


def ensure_ollama(settings: Settings) -> None:
    available, message = ollama_available(
        settings.ollama_model
    )

    if not available:
        raise RuntimeError(
            f"Evaluation requires Ollama model "
            f"{settings.ollama_model}. "
            f"{message} "
            f"Run: ollama pull {settings.ollama_model}"
        )


def evaluate_document(
    data: bytes,
    filename: str,
    case: dict,
    settings: Settings | None = None,
) -> dict:
    settings = settings or Settings()
    ensure_ollama(settings)

    repository = Repository(
        "data/outputs/evaluation.db"
    )

    report = run_review(
        data,
        filename,
        settings,
        repository,
    )

    expected_fields = case.get(
        "expected_fields",
        {},
    )

    field_results = {}
    correct_fields = 0

    for field_name, expected_value in (
        expected_fields.items()
    ):
        extracted_item = getattr(
            report.extraction.terms,
            field_name,
            None,
        )

        actual_value = (
            extracted_item.value
            if extracted_item is not None
            else None
        )

        is_correct = (
            extracted_item is not None
            and match(
                actual_value,
                expected_value,
            )
        )

        field_results[field_name] = {
            "expected": expected_value,
            "actual": normalize(actual_value),
            "correct": is_correct,
        }

        correct_fields += int(is_correct)

    extraction_accuracy = (
        correct_fields / len(expected_fields)
        if expected_fields
        else None
    )

    actual_statuses = {
        finding.rule_id: finding.status.value
        for finding in report.compliance
    }

    expected_compliance = case.get(
        "expected_compliance",
        {},
    )

    compliance_results = {}

    for rule_id, expected_status in (
        expected_compliance.items()
    ):
        actual_status = actual_statuses.get(
            rule_id
        )

        compliance_results[rule_id] = {
            "expected": expected_status,
            "actual": actual_status,
            "correct": (
                actual_status == expected_status
            ),
        }

    compliance_accuracy = (
        sum(
            int(result["correct"])
            for result in compliance_results.values()
        )
        / len(compliance_results)
        if compliance_results
        else None
    )

    actual_risks = {
        risk.category.strip().casefold()
        for risk in report.risks
    }

    expected_risks = {
        str(risk).strip().casefold()
        for risk in case.get(
            "expected_risks",
            [],
        )
    }

    if not actual_risks and not expected_risks:
        risk_precision = None
        risk_recall = None
    else:
        overlap = actual_risks & expected_risks

        risk_precision = (
            len(overlap)
            / max(1, len(actual_risks))
        )

        risk_recall = (
            len(overlap)
            / max(1, len(expected_risks))
        )

    expected_escalation = case.get(
        "expected_escalation"
    )

    escalation_accuracy = (
        report.summary.human_review_required
        == expected_escalation
        if expected_escalation is not None
        else None
    )

    result = {
        "case": case.get(
            "id",
            filename,
        ),
        "dataset_type": case.get(
            "dataset_type",
            "public_annotated",
        ),
        "filename": filename,
        "model": settings.ollama_model,
        "metrics": {
            "extraction_accuracy": (
                extraction_accuracy
            ),
            "compliance_accuracy": (
                compliance_accuracy
            ),
            "risk_precision": risk_precision,
            "risk_recall": risk_recall,
            "evidence_coverage": (
                report.verification
                .evidence_coverage
            ),
            "completion": report.completed,
            "escalation_accuracy": (
                escalation_accuracy
            ),
        },
        "field_results": field_results,
        "compliance_results": (
            compliance_results
        ),
        "actual_risks": sorted(
            actual_risks
        ),
        "expected_risks": sorted(
            expected_risks
        ),
        "human_review_required": (
            report.summary
            .human_review_required
        ),
        "escalation_reasons": (
            report.summary
            .escalation_reasons
        ),
    }

    return result


def run() -> dict:
    settings = Settings()
    ensure_ollama(settings)

    cases = json.loads(
        Path("evaluation/cases.json").read_text(
            encoding="utf-8"
        )
    )

    rows = []

    repository = Repository(
        "data/outputs/evaluation.db"
    )

    for case in cases:
        file_path = Path(case["file"])

        report = run_review(
            file_path.read_bytes(),
            file_path.name,
            settings,
            repository,
        )

        expected_fields = case.get(
            "expected_fields",
            {},
        )

        correct_fields = 0

        for field_name, expected_value in (
            expected_fields.items()
        ):
            extracted_item = getattr(
                report.extraction.terms,
                field_name,
                None,
            )

            if extracted_item and match(
                extracted_item.value,
                expected_value,
            ):
                correct_fields += 1

        actual_statuses = {
            finding.rule_id: finding.status.value
            for finding in report.compliance
        }

        expected_compliance = case.get(
            "expected_compliance",
            {},
        )

        compliance_accuracy = (
            sum(
                actual_statuses.get(rule_id)
                == expected_status
                for rule_id, expected_status
                in expected_compliance.items()
            )
            / max(
                1,
                len(expected_compliance),
            )
        )

        actual_risks = {
            risk.category.strip().casefold()
            for risk in report.risks
        }

        expected_risks = {
            str(risk).strip().casefold()
            for risk in case.get(
                "expected_risks",
                [],
            )
        }

        if (
            not actual_risks
            and not expected_risks
        ):
            risk_precision = 1.0
            risk_recall = 1.0
        else:
            overlap = (
                actual_risks
                & expected_risks
            )

            risk_precision = (
                len(overlap)
                / max(
                    1,
                    len(actual_risks),
                )
            )

            risk_recall = (
                len(overlap)
                / max(
                    1,
                    len(expected_risks),
                )
            )

        rows.append(
            {
                "case": case["id"],
                "extraction_accuracy": (
                    correct_fields
                    / max(
                        1,
                        len(expected_fields),
                    )
                ),
                "compliance_accuracy": (
                    compliance_accuracy
                ),
                "risk_precision": (
                    risk_precision
                ),
                "risk_recall": risk_recall,
                "evidence_coverage": (
                    report.verification
                    .evidence_coverage
                ),
                "completion": (
                    report.completed
                ),
                "escalation_accuracy": (
                    report.summary
                    .human_review_required
                    == case.get(
                        "expected_escalation"
                    )
                ),
            }
        )

    metric_names = [
        key
        for key in rows[0]
        if key != "case"
    ]

    metrics = {
        metric: (
            sum(
                float(row[metric])
                for row in rows
            )
            / len(rows)
        )
        for metric in metric_names
    }

    result = {
        "model": settings.ollama_model,
        "metrics": metrics,
        "cases": rows,
    }

    output_directory = Path(
        "data/outputs"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    (
        output_directory
        / "evaluation_results.json"
    ).write_text(
        json.dumps(
            result,
            indent=2,
        ),
        encoding="utf-8",
    )

    with (
        output_directory
        / "evaluation_results.csv"
    ).open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=rows[0].keys(),
        )

        writer.writeheader()
        writer.writerows(rows)

    print(
        json.dumps(
            metrics,
            indent=2,
        )
    )

    return result


if __name__ == "__main__":
    run()