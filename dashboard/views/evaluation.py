"""Read a trusted local report only. No experiments run here."""

from pathlib import Path
from typing import Annotated

import streamlit as st
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dashboard.ui import table

Fraction = Annotated[float, Field(ge=0, le=1)]
Nonnegative = Annotated[float, Field(ge=0)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Grade(Schema):
    precision: Fraction
    recall: Fraction
    f1: Fraction


class Report(Schema):
    dataset_size: int = Field(gt=0)
    accuracy: Fraction
    confusion_matrix: list[list[Annotated[int, Field(ge=0)]]]
    per_class: dict[str, Grade]
    extraction_accuracy: Fraction
    routing_correctness: Fraction
    duplicate_handling: Fraction
    latency_ms: dict[str, Nonnegative]
    tokens: int | None = Field(None, ge=0)
    estimated_cost_usd: Nonnegative | None = None
    prompt_accuracy: dict[str, Fraction]
    failure_analysis: list[str]


ARTIFACT = Path(__file__).resolve().parents[2] / "evaluation" / "results.json"
GRADES = ["Hot", "Warm", "Cold"]


def load(path):
    if not path.exists():
        return None
    if path.stat().st_size > 2_000_000:
        raise ValueError()
    data = Report.model_validate_json(path.read_bytes())
    matrix = data.confusion_matrix
    if (
        len(matrix) != 3
        or any(len(row) != 3 for row in matrix)
        or sum(map(sum, matrix)) != data.dataset_size
        or set(data.per_class) != set(GRADES)
        or set(data.prompt_accuracy) != {"v1", "v2"}
        or not {"average", "p50", "p95"} <= data.latency_ms.keys()
    ):
        raise ValueError()
    return data


def run(api):
    from dashboard.views.benchmarks import panel

    if panel():
        return
    try:
        report = load(ARTIFACT)
    except (ValueError, ValidationError, OSError):
        st.error(
            "Evaluation artifact unreadable or inconsistent with the required schema."
        )
        return
    if not report:
        st.info("Phase 9 evaluation has not been completed. No results are available.")
        st.caption(
            "Expected · evaluation/runs/<id>/summary.json or evaluation/results.json"
        )
        st.text(
            "Classification and Hot recall · Extraction and routing · Duplicate handling\nLatency, tokens and cost · Prompt comparison · Failure analysis"
        )
        return
    cols = st.columns(3)
    cols[0].metric("Dataset size", report.dataset_size)
    cols[1].metric("Classification accuracy", f"{report.accuracy:.1%}")
    cols[2].metric("Hot recall", f"{report.per_class['Hot'].recall:.1%}")
    st.subheader("Confusion matrix · actual rows, predicted columns")
    table(
        [
            {"Actual": name, **dict(zip(GRADES, row, strict=True))}
            for name, row in zip(GRADES, report.confusion_matrix, strict=True)
        ]
    )
    table(
        [
            {"Grade": name, **metrics.model_dump()}
            for name, metrics in report.per_class.items()
        ]
    )
    st.subheader("Quality, latency, usage and prompt comparison")
    st.json(
        report.model_dump(
            exclude={
                "per_class",
                "confusion_matrix",
                "accuracy",
                "dataset_size",
                "failure_analysis",
            }
        )
    )
    st.subheader("Failure analysis")
    for line in report.failure_analysis:
        st.text(line)
