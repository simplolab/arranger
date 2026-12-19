-- Repo-relative file of the arranger config. environments: the environment
-- class. service_environment_map: the service config class that wins lookup
-- on that environment (its own override or the inherited cluster class).
-- NULL when the exporter could not locate the file.
ALTER TABLE arranger_metadata.environments
    ADD COLUMN IF NOT EXISTS config_file TEXT;

-- statement
ALTER TABLE arranger_metadata.service_environment_map
    ADD COLUMN IF NOT EXISTS config_file TEXT;
