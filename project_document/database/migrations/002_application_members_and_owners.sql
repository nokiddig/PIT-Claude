BEGIN;

LOCK TABLE applications, application_members IN ACCESS EXCLUSIVE MODE;

ALTER TABLE application_members
    DROP CONSTRAINT application_members_pkey,
    ADD PRIMARY KEY (application_id, user_id, app_role);

CREATE UNIQUE INDEX idx_app_members_one_work_role
    ON application_members (application_id, user_id)
    WHERE app_role <> 'owner';

-- Chuyển đầu mối cũ thành membership owner, giữ nguyên vai trò nghiệp vụ đã cấp.
INSERT INTO application_members (application_id, user_id, app_role)
SELECT id, owner_user_id, 'owner'
FROM applications
WHERE owner_user_id IS NOT NULL
ON CONFLICT (application_id, user_id, app_role) DO NOTHING;

ALTER TABLE applications DROP COLUMN owner_user_id;

COMMIT;
