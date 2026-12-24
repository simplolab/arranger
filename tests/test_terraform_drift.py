from arranger_globals.terraform_drift import changed_resources, reverted_drift


def test_reverted_drift_excludes_unrelated_plan_changes_and_volatile_fields():
    drift = {
        "address": "test_instance.app",
        "type": "test_instance",
        "change": {
            "actions": ["update"],
            "before": {"size": 1},
            "after": {"size": 2},
        },
    }
    planned = {
        "address": "test_instance.app",
        "type": "test_instance",
        "change": {
            "actions": ["update"],
            "before": {"size": 2},
            "after": {"size": 1},
            "after_unknown": {},
        },
    }
    unrelated = {
        "address": "test_instance.other",
        "type": "test_instance",
        "change": {"actions": ["create"]},
    }
    assert reverted_drift(
        {"resource_drift": [drift], "resource_changes": [planned]}
    ) == ("update test_instance.app (size)",)
    assert changed_resources({"resource_changes": [unrelated]}) == (
        "create test_instance.other",
    )
    planned["change"]["after_unknown"] = {"size": True}
    assert (
        reverted_drift({"resource_drift": [drift], "resource_changes": [planned]}) == ()
    )
