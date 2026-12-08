BEGIN;

-- =====================================================================
-- 1. KHỞI TẠO CÁC KIỂU ENUM
-- =====================================================================
CREATE TYPE global_role_enum AS ENUM (
    'admin',        -- Toàn quyền hệ thống
    'lead',         -- Điều phối các application có membership
    'pentester',    -- Tạo & quản lý Vulnerability trong phạm vi được cấp
    'developer'     -- Chỉ xem/xử lý ứng dụng được gán trong application_members
);

CREATE TYPE app_role_enum AS ENUM (
    'owner',
    'pentester',
    'dev_maintainer',
    'dev_viewer'
);

CREATE TYPE app_criticality_enum AS ENUM ('tier1', 'tier2', 'tier3');
CREATE TYPE record_status_enum AS ENUM ('active', 'archived');

CREATE TYPE vuln_status_enum AS ENUM (
    'new',          -- Mới tạo
    'in_progress',  -- Đang sửa
    'in_review',    -- Đang review / Chờ retest
    'fixed',        -- Đã fix
    'wont_fix',     -- Không fix
    'draft'         -- Nháp nội bộ; không hiển thị cho Developer trước khi công bố.
);

CREATE TYPE vuln_severity_enum AS ENUM ('critical', 'high', 'medium', 'low', 'info');
CREATE TYPE attachment_section_enum AS ENUM ('poc', 'retest_evidence', 'general');

-- =====================================================================
-- 2. BẢNG USERS 
-- =====================================================================
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(254) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    global_role global_role_enum NOT NULL DEFAULT 'developer',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Email không phân biệt chữ hoa/chữ thường; ứng dụng chuẩn hóa về chữ thường khi lưu.
CREATE UNIQUE INDEX idx_users_email_lower ON users (LOWER(email));

-- =====================================================================
-- 3. BẢNG APPLICATIONS 
-- =====================================================================
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_code VARCHAR(20) UNIQUE NOT NULL, -- VD: PAY, CRM
    name VARCHAR(200) NOT NULL,
    description TEXT,
    owner_team VARCHAR(150),
    criticality app_criticality_enum NOT NULL DEFAULT 'tier2',
    status record_status_enum NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 4. BẢNG PHÂN QUYỀN THEO TỪNG APPLICATION
-- =====================================================================
CREATE TABLE application_members (
    application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    app_role app_role_enum NOT NULL DEFAULT 'dev_viewer',
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (application_id, user_id, app_role)
);

-- Một tài khoản có thể là owner đồng thời giữ một vai trò nghiệp vụ.
CREATE UNIQUE INDEX idx_app_members_one_work_role
    ON application_members (application_id, user_id)
    WHERE app_role <> 'owner';

-- =====================================================================
-- 5. BẢNG ENGAGEMENTS
-- =====================================================================
CREATE TABLE engagements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    scope TEXT,
    start_date DATE NOT NULL,
    end_date DATE,
    final_comment TEXT,
    status record_status_enum NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_engagements_dates CHECK (end_date IS NULL OR end_date >= start_date),
    CONSTRAINT uq_engagements_id_application UNIQUE (id, application_id)
);

-- =====================================================================
-- 6. BẢNG VULNERABILITIES
-- =====================================================================
CREATE TABLE vulnerabilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vuln_code VARCHAR(30) UNIQUE NOT NULL, -- VD: PAY-001
    application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    engagement_id UUID,

    title VARCHAR(300) NOT NULL,
    status vuln_status_enum NOT NULL DEFAULT 'draft',
    severity vuln_severity_enum NOT NULL DEFAULT 'medium',
    cvss_score NUMERIC(3, 1) CHECK (cvss_score >= 0.0 AND cvss_score <= 10.0),
    cvss_vector VARCHAR(150),

    affected_assets JSONB NOT NULL DEFAULT '[]'::jsonb,
    description TEXT NOT NULL,
    technical_details TEXT,
    poc TEXT,
    impact TEXT,
    recommendation TEXT,
    final_comment TEXT,

    created_by UUID NOT NULL REFERENCES users(id),
    assigned_to UUID REFERENCES users(id) ON DELETE SET NULL,
    due_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    fixed_at TIMESTAMPTZ,
    CONSTRAINT fk_vulnerabilities_engagement_application
        FOREIGN KEY (engagement_id, application_id)
        REFERENCES engagements (id, application_id)
        ON DELETE SET NULL (engagement_id),
    CONSTRAINT chk_vulnerabilities_affected_assets_array
        CHECK (jsonb_typeof(affected_assets) = 'array')
);

-- =====================================================================
-- 7. BẢNG ATTACHMENTS (Tệp PoC, Request Burp, Retest Evidence)
-- =====================================================================
CREATE TABLE attachments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(id) ON DELETE CASCADE,
    uploaded_by UUID NOT NULL REFERENCES users(id),
    file_name VARCHAR(255) NOT NULL,
    file_url TEXT NOT NULL,
    mime_type VARCHAR(100),
    section attachment_section_enum NOT NULL DEFAULT 'poc',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 8. BẢNG VULN_COMMENTS
-- =====================================================================
CREATE TABLE vuln_comments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id),
    content TEXT NOT NULL,
    is_edit BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 9. BẢNG VULN_STATUS_LOGS (Lịch sử đổi trạng thái & Audit)
-- =====================================================================
CREATE TABLE vuln_status_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(id) ON DELETE CASCADE,
    changed_by UUID NOT NULL REFERENCES users(id),
    old_status vuln_status_enum,
    new_status vuln_status_enum NOT NULL,
    note TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 10. BẢNG TAGS & LIÊN KẾT N-N
-- =====================================================================
CREATE TABLE tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(50) UNIQUE NOT NULL,
    color_hex VARCHAR(7) DEFAULT '#64748b'
);

CREATE TABLE vulnerability_tags (
    vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(id) ON DELETE CASCADE,
    tag_id UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (vulnerability_id, tag_id)
);

-- =====================================================================
-- 11. INDEX TỐI ƯU TRUY VẤN
-- =====================================================================
CREATE INDEX idx_vulns_app_status ON vulnerabilities(application_id, status);
CREATE INDEX idx_vulns_engagement ON vulnerabilities(engagement_id);
CREATE INDEX idx_vulns_severity ON vulnerabilities(severity);
CREATE INDEX idx_vulns_assigned ON vulnerabilities(assigned_to);
CREATE INDEX idx_comments_vuln ON vuln_comments(vulnerability_id, created_at);
CREATE INDEX idx_status_logs_vuln ON vuln_status_logs(vulnerability_id, changed_at);

COMMIT;
