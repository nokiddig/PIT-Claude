BEGIN;

CREATE TYPE record_status_enum AS ENUM ('active', 'archived');

ALTER TABLE applications
    ADD COLUMN status record_status_enum NOT NULL DEFAULT 'active',
    ADD COLUMN owner_user_id UUID REFERENCES users(id) ON DELETE SET NULL;

ALTER TABLE engagements
    ADD COLUMN status record_status_enum NOT NULL DEFAULT 'active';

COMMIT;
