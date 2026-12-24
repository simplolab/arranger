import io

from arranger_cdktn.terraform_apply_summary import (
    TerraformJsonUiStream,
    parse_apply_change_summary,
    render_terraform_json_ui_line,
)


def _summary(**counts: int) -> str:
    changes = {"add": 0, "change": 0, "remove": 0, "operation": "apply", **counts}
    return (
        '{"@level":"info","@message":"Apply complete! Resources: '
        f'{changes["add"]} added, {changes["change"]} changed, {changes["remove"]} destroyed.",'
        '"@module":"terraform.ui","type":"change_summary","changes":'
        + __import__("json").dumps(changes)
        + "}"
    )


def test_a_zero_apply_summary_is_not_a_mutation():
    summary = parse_apply_change_summary(_summary() + "\n")

    assert summary is not None
    assert summary.as_payload() == {
        "changed": False,
        "resources_added": 0,
        "resources_changed": 0,
        "resources_destroyed": 0,
        "resources_imported": 0,
    }


def test_any_counted_resource_is_a_mutation():
    summary = parse_apply_change_summary(
        '{"type":"change_summary","changes":{"add":0,"change":1,"remove":0,"import":2,"operation":"apply"},"@message":"done"}'
    )

    assert summary is not None
    assert summary.mutated is True
    assert summary.as_payload()["resources_changed"] == 1
    assert summary.as_payload()["resources_imported"] == 2


def test_import_is_optional_for_older_terraform():
    summary = parse_apply_change_summary(
        '{"type":"change_summary","changes":{"add":0,"change":0,"remove":0,"operation":"apply"},"@message":"done"}'
    )

    assert summary is not None
    assert summary.imported == 0
    assert summary.mutated is False


def test_cdktf_keeps_the_apply_sentence_and_a_plan_line_does_not_count():
    stream = "\n".join(
        [
            "example-stack  Apply complete! Resources: 0 added, 0 changed, 0 destroyed.",
            "Plan: 3 to add, 0 to change, 0 to destroy.",
            '{"type":"change_summary","changes":{"add":3,"change":0,"remove":0,"operation":"plan"},"@message":"Plan: 3 to add, 0 to change, 0 to destroy."}',
            '{"@level":"debug","@message":"still refreshing","type":"log"}',
        ]
    )

    summary = parse_apply_change_summary(stream)

    assert summary is not None
    assert summary.as_payload()["changed"] is False
    assert summary.added == 0


def test_an_import_is_read_from_the_apply_sentence():
    summary = parse_apply_change_summary(
        "Apply complete! Resources: 2 imported, 1 added, 0 changed, 3 destroyed."
    )

    assert summary is not None
    assert summary.imported == 2
    assert summary.added == 1
    assert summary.destroyed == 3
    assert summary.mutated is True


def test_a_truncated_apply_sentence_is_not_a_summary():
    assert (
        parse_apply_change_summary(
            "Apply complete! Resources: 0 added, 0 changed, 0 destroyed"
        )
        is None
    )


def test_the_last_apply_summary_wins_and_a_broken_one_is_skipped():
    stream = "\n".join(
        [
            '{"type":"change_summary","changes":{"add":"nope","change":0,"remove":0,"operation":"apply"}}',
            '{"type":"change_summary","changes":{"add":4,"change":0,"remove":0,"operation":"apply"},"@message":"done"}',
            "not json {",
        ]
    )

    summary = parse_apply_change_summary(stream)

    assert summary is not None
    assert summary.added == 4


def test_ansi_wrapped_json_still_parses():
    line = "\x1b[32m" + _summary(remove=1) + "\x1b[0m"
    summary = parse_apply_change_summary(line)

    assert summary is not None
    assert summary.destroyed == 1
    assert summary.mutated is True


def test_a_diagnostic_keeps_the_explanation_address_and_snippet():
    rendered = render_terraform_json_ui_line(
        '{"@message":"Error: Invalid function argument","type":"diagnostic",'
        '"diagnostic":{"severity":"error","summary":"Invalid function argument",'
        '"detail":"Invalid value for \\"path\\" parameter: no file exists at missing.",'
        '"address":"aws_instance.example",'
        '"range":{"filename":"main.tf","start":{"line":12,"column":3,"byte":100},'
        '"end":{"line":12,"column":20,"byte":120}},'
        '"snippet":{"context":"resource \\"aws_instance\\" \\"example\\"",'
        '"code":"  ami = file(\\"missing\\")","start_line":12,'
        '"highlight_start_offset":8,"highlight_end_offset":22,"values":[]}}}'
    )

    assert rendered == "\n".join(
        [
            "Error: Invalid function argument",
            "main.tf:12",
            'resource "aws_instance" "example"',
            '  ami = file("missing")',
            'Invalid value for "path" parameter: no file exists at missing.',
            "aws_instance.example",
        ]
    )


def test_a_plan_change_keeps_the_attribute_diff_and_hides_sensitive_values():
    rendered = render_terraform_json_ui_line(
        '{"@message":"aws_instance.a: Plan to update","type":"planned_change",'
        '"change":{"action":"update",'
        '"before":{"ami":"ami-old","token":"secret-old"},'
        '"after":{"ami":"ami-new","token":"secret-new"},'
        '"before_sensitive":{"token":true},"after_sensitive":{"token":true}}}'
    )

    assert rendered == "\n".join(
        [
            "aws_instance.a: Plan to update",
            '~ ami = "ami-old" -> "ami-new"',
            "~ token = (sensitive)",
        ]
    )
    assert "secret-old" not in rendered
    assert "secret-new" not in rendered


def test_a_plan_record_keeps_attribute_diffs_that_are_not_in_the_message():
    rendered = render_terraform_json_ui_line(
        '{"@message":"-verbose flag enabled, printing plan","type":"test_plan",'
        '"test_plan":{"resource_changes":[{"address":"aws_instance.primary",'
        '"change":{"actions":["update"],"before":{"ami":"ami-old"},'
        '"after":{"ami":"ami-new"},"after_unknown":{"id":true},'
        '"before_sensitive":{},"after_sensitive":{}}}]}}'
    )

    assert rendered == "\n".join(
        [
            "-verbose flag enabled, printing plan",
            "aws_instance.primary",
            '~ ami = "ami-old" -> "ami-new"',
            "+ id = (known after apply)",
        ]
    )


def test_a_planned_change_without_values_stays_the_message():
    rendered = render_terraform_json_ui_line(
        '{"type":"planned_change","@message":"aws_instance.a: Plan to update",'
        '"change":{"action":"update"}}'
    )

    assert rendered == "aws_instance.a: Plan to update"


def test_json_ui_lines_render_as_their_message_and_other_lines_stay():
    message = render_terraform_json_ui_line(
        '{"type":"change_summary","@message":"Apply complete! Resources: 0 added, 0 changed, 0 destroyed.","changes":{"operation":"apply"}}'
    )
    assert message == "Apply complete! Resources: 0 added, 0 changed, 0 destroyed."
    assert render_terraform_json_ui_line("cdktf stack synthesized") is None


def test_the_stream_reassembles_a_split_json_line():
    sink = io.StringIO()
    stream = TerraformJsonUiStream(sink)
    line = '{"type":"apply_complete","@message":"aws_instance.a: Creation complete"}\n'
    stream.write(line[:20])
    stream.write(line[20:])
    stream.write("plain log\n")
    stream.close()

    assert sink.getvalue() == "aws_instance.a: Creation complete\nplain log\n"
