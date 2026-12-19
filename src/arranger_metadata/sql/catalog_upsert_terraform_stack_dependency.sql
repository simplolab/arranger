INSERT INTO arranger_metadata.terraform_stack_dependencies (
    stack_a,
    stack_b,
    relation_type,
    source,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (%s, %s, %s, %s, TRUE, now(), NULL)
ON CONFLICT (stack_a, stack_b, relation_type, source) DO UPDATE SET
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
