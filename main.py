import json
from pathlib import Path

import pandas as pd
import streamlit as st

from app.agents.agents import ollama_available
from app.config import Settings
from app.db.repository import Repository
from app.graph.workflow import run_review
from app.models.schemas import HumanReviewDecision, ReviewStatus


st.set_page_config(
    page_title="Financial Deal Review",
    layout="wide",
)

settings = Settings()
repository = Repository(settings.database_path)

ollama_ok, connection_message = ollama_available(
    settings.ollama_model
)


st.title("Financial Deal Review")

st.caption(
    "Commercial-loan decision support. Illustrative policies only; "
    "no loan is approved or rejected automatically."
)

section = st.sidebar.radio(
    "Section",
    [
        "Review a Deal",
        "Monitoring",
        "Evaluation",
    ],
)

st.sidebar.caption(
    f"Model: `{settings.ollama_model}`"
)

if ollama_ok:
    st.sidebar.success(connection_message)
else:
    st.sidebar.error(connection_message)


# REVIEW A DEAL
if section == "Review a Deal":

    upload = st.file_uploader(
        "Upload a PDF or UTF-8 TXT agreement or term sheet",
        type=["pdf", "txt"],
    )

    # Store the uploaded file so the Evaluation page can reuse it.
    if upload is not None:
        st.session_state["uploaded_document"] = {
            "filename": upload.name,
            "data": upload.getvalue(),
        }

    if st.button(
        "Start review",
        type="primary",
        disabled=upload is None or not ollama_ok,
    ):
        try:
            with st.status(
                "Review workflow running",
                expanded=True,
            ) as status:

                st.write("Validating and parsing document")

                report = run_review(
                    upload.getvalue(),
                    upload.name,
                    settings,
                    repository,
                )

                st.session_state["report"] = report

                status.update(
                    label="Review complete",
                    state="complete",
                )

        except Exception as exc:
            st.error(str(exc))

    report = st.session_state.get("report")

    if report:

        for warning in report.warnings:
            st.warning(warning)

        status_col, latency_col, retry_col = st.columns(3)

        status_col.metric(
            "Status",
            report.review_status.value
            .replace("_", " ")
            .title(),
        )

        latency_col.metric(
            "Latency",
            f"{report.latency_ms:.0f} ms",
        )

        retry_col.metric(
            "Retries",
            report.retries,
        )

        # Extracted terms
        st.subheader("Extracted terms and evidence")
        st.write(
        report.extraction.terms.model_dump(mode="json")
        )
        term_rows = []

        for field_name in report.extraction.terms.model_fields:
            if field_name == "missing_fields":
                continue

            field_value = getattr(
                report.extraction.terms,
                field_name,
                None,
            )

            if field_value is None:
                continue

            evidence_text = " | ".join(
                (
                    f"p.{evidence.page or '-'} "
                    f"¶{evidence.paragraph or '-'}: "
                    f"{evidence.excerpt}"
                )
                for evidence in field_value.evidence
            )

            term_rows.append(
                {
                    "Field": field_name.replace("_", " ").title(),
                    "Value": str(field_value.value),
                    "Evidence": evidence_text,
                }
            )  

        if term_rows:
            st.dataframe(
                pd.DataFrame(term_rows),
                width="stretch",
                hide_index=True,
            )
        else:
            st.info(
                "No supported terms were extracted."
            )

        if report.extraction.terms.missing_fields:
            st.info(
                "Missing fields: "
                + ", ".join(
                    report.extraction.terms.missing_fields
                )
            )

        # Compliance
        st.subheader(
            "Illustrative compliance results"
        )

        compliance_rows = []

        for finding in report.compliance:

            compliance_rows.append(
                {
                    "Rule": finding.rule_name,
                    "Status": finding.status.value,
                    "Severity": (
                        finding.severity.value.title()
                    ),
                    "Observed value": (
                        str(finding.observed_value)
                        if finding.observed_value
                        is not None
                        else "Not available"
                    ),
                    "Requirement": (
                        str(finding.requirement)
                        if finding.requirement
                        is not None
                        else "Not specified"
                    ),
                    "Explanation": finding.explanation,
                }
            )

        if compliance_rows:
            st.dataframe(
                pd.DataFrame(compliance_rows),
                width="stretch",
                hide_index=True,
            )
        else:
            st.info(
                "No compliance findings were generated."
            )

        # Risks
        st.subheader("Risks")

        if report.risks:

            risk_rows = []

            for risk in report.risks:

                risk_rows.append(
                    {
                        "Category": risk.category,
                        "Risk": risk.title,
                        "Severity": (
                            risk.severity.value.title()
                        ),
                        "Confidence": (
                            f"{risk.confidence:.0%}"
                        ),
                        "Type": risk.finding_type,
                        "Explanation": risk.explanation,
                        "Mitigation": risk.mitigation,
                    }
                )

            st.dataframe(
                pd.DataFrame(risk_rows),
                width="stretch",
                hide_index=True,
            )

        else:
            st.info(
                "No evidence-supported risks "
                "were generated."
            )

        # Verification
        st.subheader("Verification")

        if report.verification.issues:

            for issue in report.verification.issues:
                st.warning(
                    f"{issue.code}: {issue.message}"
                )

        else:
            st.success(
                "Verification checks passed."
            )

        # Review memorandum
        st.subheader("Review memorandum")

        st.text(report.summary.memorandum)

        # Human review
        st.subheader("Human review")

        notes = st.text_area(
            "Reviewer notes",
            key=(
                f"reviewer_notes_"
                f"{report.review_id}"
            ),
        )

        approve_col, changes_col = st.columns(2)

        if approve_col.button(
            "Approve for further review",
            key=f"approve_{report.review_id}",
        ):

            repository.save_decision(
                HumanReviewDecision(
                    review_id=report.review_id,
                    status=ReviewStatus.APPROVED,
                    reviewer_notes=notes,
                )
            )

            st.success(
                "Recorded as approved for further "
                "review. This is not final loan approval."
            )

        if changes_col.button(
            "Request changes",
            key=f"changes_{report.review_id}",
        ):

            repository.save_decision(
                HumanReviewDecision(
                    review_id=report.review_id,
                    status=(
                        ReviewStatus.REQUEST_CHANGES
                    ),
                    reviewer_notes=notes,
                )
            )

            st.success(
                "Change request recorded."
            )


# Monitoring

elif section == "Monitoring":

    st.header("Local monitoring")

    metrics = repository.metrics()

    metric_columns = st.columns(6)

    metric_values = [
        (
            "Success",
            metrics.success_rate,
            True,
        ),
        (
            "Completion",
            metrics.completion_rate,
            True,
        ),
        (
            "Avg latency",
            metrics.average_latency_ms,
            False,
        ),
        (
            "Avg retries",
            metrics.average_retries,
            False,
        ),
        (
            "Escalation",
            metrics.escalation_rate,
            True,
        ),
        (
            "Evidence",
            metrics.evidence_coverage,
            True,
        ),
    ]

    for column, (
        label,
        value,
        is_percentage,
    ) in zip(metric_columns, metric_values):

        if is_percentage:
            display_value = f"{value:.1%}"
        else:
            display_value = f"{value:.1f}"

        if label == "Avg latency":
            display_value += " ms"

        column.metric(
            label,
            display_value,
        )

    st.subheader("Recent reviews")

    review_rows = repository.rows()

    if review_rows:
        st.dataframe(
            pd.DataFrame(review_rows),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "No reviews have been recorded yet."
        )

    st.subheader("Human review history")

    decision_rows = repository.rows(
        "decisions"
    )

    if decision_rows:
        st.dataframe(
            pd.DataFrame(decision_rows),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "No human-review decisions "
            "have been recorded yet."
        )

#Evaluation

elif section == "Evaluation":

    st.header("Evaluation")

    st.write(
        f"Current model: "
        f"`{settings.ollama_model}`."
    )

    evaluation_type = st.radio(
        "Evaluation type",
        [
            "Uploaded public document",
            "Built-in synthetic benchmark",
        ],
    )

    # Uploaded public document evaluation

    if evaluation_type == "Uploaded public document":
        uploaded_document = st.session_state.get(
        "uploaded_document"
    )

    if uploaded_document is None:
        st.info(
            "Upload and review a document in "
            "'Review a Deal' first."
        )

    else:
        st.write(
            "**Selected document:** "
            f"{uploaded_document['filename']}"
        )

        annotation_path = Path(
            "evaluation/public_case.json"
        )

        if not annotation_path.exists():
            st.error(
                "Ground-truth file not found: "
                "evaluation/public_case.json"
            )

        else:
            st.caption(
                "Metrics are calculated against the "
                "manually annotated public case."
            )

            if st.button(
                "Evaluate uploaded document",
                disabled=not ollama_ok,
            ):
                try:
                    from evaluation.run_evals import (
                        evaluate_document,
                    )

                    annotation_data = json.loads(
                        annotation_path.read_text(
                            encoding="utf-8"
                        )
                    )

                    with st.spinner(
                        "Evaluating uploaded document..."
                    ):
                        public_result = evaluate_document(
                            data=uploaded_document["data"],
                            filename=uploaded_document[
                                "filename"
                            ],
                            case=annotation_data,
                            settings=settings,
                        )

                    st.session_state[
                        "public_evaluation"
                    ] = public_result

                    output_path = Path(
                        "data/outputs/"
                        "public_evaluation_results.json"
                    )

                    output_path.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )

                    output_path.write_text(
                        json.dumps(
                            public_result,
                            indent=2,
                            default=str,
                        ),
                        encoding="utf-8",
                    )

                    st.success(
                        "Public-document evaluation complete."
                    )

                except Exception as exc:
                    st.error(str(exc))

            public_result = st.session_state.get(
                "public_evaluation"
            )

            if public_result:
                st.subheader(
                    "Real-document metrics"
                )

                metric_rows = []

                for key, value in public_result[
                    "metrics"
                ].items():
                    if value is None:
                        continue

                    if isinstance(value, bool):
                        display_value = (
                            "Passed"
                            if value
                            else "Failed"
                        )
                    elif isinstance(
                        value,
                        (int, float),
                    ):
                        display_value = f"{value:.1%}"
                    else:
                        display_value = str(value)

                    metric_rows.append(
                        {
                            "Metric": key
                            .replace("_", " ")
                            .title(),
                            "Score": display_value,
                        }
                    )

                st.dataframe(
                    pd.DataFrame(metric_rows),
                    width="stretch",
                    hide_index=True,
                )

                st.subheader(
                    "Extracted-field comparison"
                )

                field_rows = []

                for field_name, comparison in (
                    public_result[
                        "field_results"
                    ].items()
                ):
                    field_rows.append(
                        {
                            "Field": field_name
                            .replace("_", " ")
                            .title(),
                            "Expected": str(
                                comparison["expected"]
                            ),
                            "Actual": str(
                                comparison["actual"]
                            ),
                            "Correct": comparison[
                                "correct"
                            ],
                        }
                    )

                if field_rows:
                    st.dataframe(
                        pd.DataFrame(field_rows),
                        width="stretch",
                        hide_index=True,
                    )

                st.subheader(
                    "Compliance comparison"
                )

                public_compliance_rows = []

                for rule_id, comparison in (
                    public_result[
                        "compliance_results"
                    ].items()
                ):
                    public_compliance_rows.append(
                        {
                            "Rule": rule_id,
                            "Expected": comparison[
                                "expected"
                            ],
                            "Actual": comparison[
                                "actual"
                            ],
                            "Correct": comparison[
                                "correct"
                            ],
                        }
                    )

                if public_compliance_rows:
                    st.dataframe(
                        pd.DataFrame(
                            public_compliance_rows
                        ),
                        width="stretch",
                        hide_index=True,
                    )

# Synthetic benchmark
else:
    st.info(
        "This benchmark runs on the five "
        "built-in synthetic loan cases in "
        "`evaluation/cases.json`."
    )

    if st.button(
        "Run built-in synthetic benchmark",
        disabled=not ollama_ok,
    ):
        try:
            from evaluation.run_evals import run

            with st.spinner(
                "Running synthetic benchmark..."
            ):
                run()

            st.success(
                "Synthetic benchmark complete."
            )

        except Exception as exc:
            st.error(str(exc))

    results_path = Path(
        "data/outputs/evaluation_results.json"
    )

    if results_path.exists():
        result = json.loads(
            results_path.read_text(
                encoding="utf-8"
            )
        )

        st.subheader("Metrics")

        synthetic_metric_rows = [
            {
                "Metric": key
                .replace("_", " ")
                .title(),
                "Score": f"{value:.1%}",
            }
            for key, value
            in result["metrics"].items()
        ]

        st.dataframe(
            pd.DataFrame(
                synthetic_metric_rows
            ),
            width="stretch",
            hide_index=True,
        )

        case_dataframe = pd.DataFrame(
            result["cases"]
        )

        st.subheader("Case results")

        st.dataframe(
            case_dataframe,
            width="stretch",
            hide_index=True,
        )

    else:
        st.info(
            "No synthetic benchmark "
            "results are present."
        )