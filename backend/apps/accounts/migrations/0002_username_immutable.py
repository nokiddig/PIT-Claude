from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION users_username_immutable() RETURNS trigger AS $$
BEGIN
    IF NEW.username IS DISTINCT FROM OLD.username THEN
        RAISE EXCEPTION 'users.username is immutable' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_username_immutable
    BEFORE UPDATE OF username ON users
    FOR EACH ROW EXECUTE FUNCTION users_username_immutable();
"""

REVERSE = """
DROP TRIGGER IF EXISTS trg_users_username_immutable ON users;
DROP FUNCTION IF EXISTS users_username_immutable();
"""


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
