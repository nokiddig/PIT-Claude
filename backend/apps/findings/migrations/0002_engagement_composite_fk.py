from django.db import migrations

# Same guarantees as database/migrations/003 in the reference schema:
# a report can only link to an engagement of the same application, and affected_assets is a JSON array.
FORWARD = """
ALTER TABLE vulnerabilities
    ADD CONSTRAINT fk_vulnerabilities_engagement_application
        FOREIGN KEY (engagement_id, application_id)
        REFERENCES engagements (id, application_id)
        ON DELETE SET NULL (engagement_id),
    ADD CONSTRAINT chk_vulnerabilities_affected_assets_array
        CHECK (jsonb_typeof(affected_assets) = 'array');
"""

REVERSE = """
ALTER TABLE vulnerabilities
    DROP CONSTRAINT IF EXISTS fk_vulnerabilities_engagement_application,
    DROP CONSTRAINT IF EXISTS chk_vulnerabilities_affected_assets_array;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("findings", "0001_initial"),
        ("engagements", "0001_initial"),
    ]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
