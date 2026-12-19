-- Image repository a service runs in one environment, when it is not the
-- service name. Absent means default_image() named this service. The build
-- list stays service_repos; this column does not add a second build.
ALTER TABLE arranger_metadata.service_environment_map
    ADD COLUMN IF NOT EXISTS image_name TEXT;
