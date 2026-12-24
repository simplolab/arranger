"""Compatibility imports for the shared Terraform change summary parser."""

from arranger_globals.terraform_apply_summary import (
    ApplyChangeSummary,
    TerraformJsonUiStream,
    parse_apply_change_summary,
    render_terraform_json_ui_line,
)

__all__ = [
    "ApplyChangeSummary",
    "TerraformJsonUiStream",
    "parse_apply_change_summary",
    "render_terraform_json_ui_line",
]
