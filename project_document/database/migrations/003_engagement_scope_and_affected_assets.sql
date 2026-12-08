BEGIN;

-- Let the migration fail on inconsistent legacy rows instead of changing report data.
ALTER TABLE engagements
    ADD CONSTRAINT uq_engagements_id_application UNIQUE (id, application_id);

ALTER TABLE vulnerabilities
    ADD CONSTRAINT fk_vulnerabilities_engagement_application
        FOREIGN KEY (engagement_id, application_id)
        REFERENCES engagements (id, application_id)
        ON DELETE SET NULL (engagement_id),
    ADD CONSTRAINT chk_vulnerabilities_affected_assets_array
        CHECK (jsonb_typeof(affected_assets) = 'array');

ALTER TABLE vulnerabilities
    DROP CONSTRAINT vulnerabilities_engagement_id_fkey;

COMMIT;
