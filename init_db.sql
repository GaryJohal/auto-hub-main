-- =============================================================================
-- BUSINESS-LEVEL APPLICATION SCHEMA
-- =============================================================================
-- Covers:
--   1. Enhanced RBAC (roles, permissions, users)
--   2. Microsoft SSO / Azure AD integration
--   3. Flexible multi-auth integrations with encrypted credentials
--   4. Agent configurations
-- =============================================================================

-- ---------------------------------------------------------------------------
-- EXTENSIONS
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "pgcrypto";   -- pgp_sym_encrypt / pgp_sym_decrypt
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";  -- uuid_generate_v4()


-- =============================================================================
-- 1. RBAC — ROLES
-- =============================================================================

CREATE TABLE roles (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(50)  UNIQUE NOT NULL,
    display_name VARCHAR(100),
    description TEXT,
    is_system   BOOLEAN NOT NULL DEFAULT FALSE,   -- TRUE = cannot be deleted
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    priority    INT     NOT NULL DEFAULT 0,        -- higher = more privileged
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Seed default roles
INSERT INTO roles (name, display_name, description, is_system, priority) VALUES
    ('superadmin', 'Super Administrator', 'Full unrestricted access', TRUE, 100),
    ('admin',      'Administrator',       'Hardware admin with full access', TRUE, 80),
    ('manager',    'Manager',             'Can manage users and view all agents', FALSE, 50),
    ('user',       'Standard User',       'Standard user with basic access', TRUE, 10),
    ('readonly',   'Read-Only',           'View-only access across the platform', FALSE, 5);


-- =============================================================================
-- 2. RBAC — PERMISSIONS
-- =============================================================================

CREATE TYPE permission_action AS ENUM (
    'create', 'read', 'update', 'delete', 'execute', 'export', 'manage'
);

CREATE TABLE permission_categories (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) UNIQUE NOT NULL,   -- e.g. 'agents', 'integrations', 'users'
    description TEXT
);

INSERT INTO permission_categories (name, description) VALUES
    ('agents',       'Permissions related to agent management'),
    ('integrations', 'Permissions related to third-party integrations'),
    ('users',        'Permissions related to user and role management'),
    ('configs',      'Permissions related to system configuration'),
    ('audit',        'Permissions related to audit logs and reporting');

CREATE TABLE permissions (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) UNIQUE NOT NULL,   -- e.g. 'agents:read'
    display_name VARCHAR(150),
    description TEXT,
    category_id INT REFERENCES permission_categories(id) ON DELETE SET NULL,
    action      permission_action NOT NULL,
    resource    VARCHAR(100) NOT NULL,           -- e.g. 'agents', 'integrations'
    is_system   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO permissions (name, display_name, action, resource, category_id, is_system) VALUES
    -- Agents
    ('agents:read',    'View Agents',         'read',    'agents',       1, TRUE),
    ('agents:create',  'Create Agents',       'create',  'agents',       1, TRUE),
    ('agents:update',  'Update Agents',       'update',  'agents',       1, TRUE),
    ('agents:delete',  'Delete Agents',       'delete',  'agents',       1, TRUE),
    ('agents:execute', 'Execute Agents',      'execute', 'agents',       1, TRUE),
    -- Integrations
    ('integrations:read',   'View Integrations',   'read',   'integrations', 2, TRUE),
    ('integrations:create', 'Create Integrations', 'create', 'integrations', 2, TRUE),
    ('integrations:update', 'Update Integrations', 'update', 'integrations', 2, TRUE),
    ('integrations:delete', 'Delete Integrations', 'delete', 'integrations', 2, TRUE),
    ('integrations:manage', 'Manage Integrations', 'manage', 'integrations', 2, TRUE),
    -- Users
    ('users:read',   'View Users',   'read',   'users', 3, TRUE),
    ('users:create', 'Create Users', 'create', 'users', 3, TRUE),
    ('users:update', 'Update Users', 'update', 'users', 3, TRUE),
    ('users:delete', 'Delete Users', 'delete', 'users', 3, TRUE),
    ('users:manage', 'Manage Roles', 'manage', 'users', 3, TRUE),
    -- Configs
    ('configs:read',   'View Configs',   'read',   'configs', 4, TRUE),
    ('configs:update', 'Update Configs', 'update', 'configs', 4, TRUE),
    -- Audit
    ('audit:read',   'View Audit Logs',   'read',   'audit', 5, TRUE),
    ('audit:export', 'Export Audit Logs', 'export', 'audit', 5, TRUE);

CREATE TABLE role_permissions (
    role_id       INT REFERENCES roles(id) ON DELETE CASCADE,
    permission_id INT REFERENCES permissions(id) ON DELETE CASCADE,
    granted_by    INT,                            -- user_id who granted (nullable at init)
    granted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (role_id, permission_id)
);

-- Grant all permissions to superadmin and admin
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p WHERE r.name IN ('superadmin', 'admin');

-- Grant scoped permissions to manager
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r
JOIN permissions p ON p.name IN (
    'agents:read', 'agents:execute',
    'integrations:read',
    'users:read', 'users:create', 'users:update',
    'configs:read',
    'audit:read'
)
WHERE r.name = 'manager';

-- Grant read + execute to standard user
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r
JOIN permissions p ON p.name IN ('agents:read', 'agents:execute', 'integrations:read')
WHERE r.name = 'user';

-- Grant only read to readonly
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r
JOIN permissions p ON p.action = 'read'
WHERE r.name = 'readonly';


-- =============================================================================
-- 3. USERS  (Microsoft SSO / Azure AD)
-- =============================================================================

CREATE TYPE user_status AS ENUM ('active', 'inactive', 'suspended', 'pending');

CREATE TABLE users (
    id                  SERIAL PRIMARY KEY,
    uuid                UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,

    -- Core identity
    username            VARCHAR(100) UNIQUE NOT NULL,
    email               VARCHAR(255) UNIQUE NOT NULL,
    display_name        VARCHAR(150),
    first_name          VARCHAR(100),
    last_name           VARCHAR(100),
    avatar_url          TEXT,

    -- Microsoft / Azure AD SSO fields
    azure_oid           VARCHAR(255) UNIQUE,      -- Azure Object ID (immutable)
    azure_tenant_id     VARCHAR(255),              -- Azure Tenant ID
    azure_upn           VARCHAR(255),              -- User Principal Name (may differ from email)
    azure_groups        TEXT[],                    -- Azure AD group memberships (synced)
    sso_provider        VARCHAR(50)  NOT NULL DEFAULT 'microsoft',

    -- Account state
    status              user_status  NOT NULL DEFAULT 'active',
    is_service_account  BOOLEAN      NOT NULL DEFAULT FALSE,
    password_hash       VARCHAR(255),              -- NULL for SSO-only users
    mfa_enabled         BOOLEAN      NOT NULL DEFAULT FALSE,
    mfa_secret          TEXT,                      -- encrypted TOTP secret if applicable

    -- Profile / org info
    department          VARCHAR(150),
    job_title           VARCHAR(150),
    office_location     VARCHAR(150),
    phone_number        VARCHAR(30),
    timezone            VARCHAR(60)  DEFAULT 'UTC',
    locale              VARCHAR(10)  DEFAULT 'en-US',

    -- Session / access tracking
    last_login_at       TIMESTAMPTZ,
    last_login_ip       INET,
    login_count         INT          NOT NULL DEFAULT 0,
    failed_login_count  INT          NOT NULL DEFAULT 0,
    locked_until        TIMESTAMPTZ,

    -- Token management
    refresh_token_hash  VARCHAR(255),              -- hashed app-level refresh token
    token_version       INT          NOT NULL DEFAULT 1,  -- bump to invalidate all sessions

    -- Audit
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    created_by          INT,                       -- admin user who provisioned (NULL = self via SSO)
    deactivated_at      TIMESTAMPTZ,
    deactivated_by      INT
);

CREATE TABLE user_roles (
    user_id     INT REFERENCES users(id) ON DELETE CASCADE,
    role_id     INT REFERENCES roles(id) ON DELETE CASCADE,
    granted_by  INT REFERENCES users(id) ON DELETE SET NULL,
    granted_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at  TIMESTAMPTZ,                       -- optional time-bound role
    PRIMARY KEY (user_id, role_id)
);

-- Per-user permission overrides (grant or revoke beyond role baseline)
CREATE TYPE permission_override_type AS ENUM ('grant', 'revoke');

CREATE TABLE user_permission_overrides (
    id            SERIAL PRIMARY KEY,
    user_id       INT REFERENCES users(id) ON DELETE CASCADE,
    permission_id INT REFERENCES permissions(id) ON DELETE CASCADE,
    override_type permission_override_type NOT NULL,
    reason        TEXT,
    granted_by    INT REFERENCES users(id) ON DELETE SET NULL,
    granted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at    TIMESTAMPTZ,
    UNIQUE (user_id, permission_id)
);


-- =============================================================================
-- 4. AGENT CONFIGURATIONS
-- =============================================================================

CREATE TABLE agents (
    id          SERIAL PRIMARY KEY,
    uuid        UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    name        VARCHAR(100) UNIQUE NOT NULL,
    display_name VARCHAR(150),
    description TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    icon        VARCHAR(100),
    status      VARCHAR(50) NOT NULL DEFAULT 'active',
    version     VARCHAR(50) NOT NULL DEFAULT '1.0.0',
    tags        TEXT[],
    created_by  INT REFERENCES users(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE agent_configs (
    id           SERIAL PRIMARY KEY,
    agent_id     INT REFERENCES agents(id) ON DELETE CASCADE,
    config_key   VARCHAR(100) NOT NULL,
    config_value TEXT,
    is_secret    BOOLEAN NOT NULL DEFAULT FALSE,    -- if TRUE, value is encrypted
    description  TEXT,
    updated_by   INT REFERENCES users(id) ON DELETE SET NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (agent_id, config_key)
);



-- =============================================================================
-- 7. USEFUL INDEXES
-- =============================================================================

CREATE INDEX idx_users_azure_oid    ON users(azure_oid);
CREATE INDEX idx_users_email        ON users(email);
CREATE INDEX idx_users_status       ON users(status);
CREATE INDEX idx_user_roles         ON user_roles(user_id, role_id);


-- =============================================================================
-- 8. UPDATED_AT TRIGGER (auto-maintain updated_at columns)
-- =============================================================================

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_updated_at              BEFORE UPDATE ON users              FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_roles_updated_at              BEFORE UPDATE ON roles              FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_agents_updated_at             BEFORE UPDATE ON agents             FOR EACH ROW EXECUTE FUNCTION set_updated_at();


-- =============================================================================
-- 9. HELPER VIEW — Effective User Permissions
-- =============================================================================
-- Resolves final permission set for a user:
--   base role permissions  ∪  granted overrides  ∖  revoked overrides

CREATE VIEW vw_user_effective_permissions AS
SELECT DISTINCT
    u.id        AS user_id,
    u.email,
    p.name      AS permission,
    p.resource,
    p.action,
    'role'      AS source
FROM users u
JOIN user_roles ur        ON ur.user_id = u.id
                         AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
JOIN role_permissions rp  ON rp.role_id = ur.role_id
JOIN permissions p        ON p.id = rp.permission_id

UNION

-- explicitly granted individual overrides
SELECT
    u.id, u.email, p.name, p.resource, p.action, 'override_grant'
FROM users u
JOIN user_permission_overrides upo ON upo.user_id = u.id
                                   AND upo.override_type = 'grant'
                                   AND (upo.expires_at IS NULL OR upo.expires_at > NOW())
JOIN permissions p ON p.id = upo.permission_id

EXCEPT

-- subtract explicitly revoked overrides
SELECT
    u.id, u.email, p.name, p.resource, p.action, 'override_grant'
FROM users u
JOIN user_permission_overrides upo ON upo.user_id = u.id
                                   AND upo.override_type = 'revoke'
JOIN permissions p ON p.id = upo.permission_id;