const { pool } = require('../config/db');

async function getUserAuthorizationContext(usernameOrEmail) {
  const query = `
    SELECT
      u.id,
      u.uuid,
      u.username,
      u.email,
      u.display_name,
      u.status,
      COALESCE(role_data.roles, '[]'::json) AS roles,
      COALESCE(permission_data.permissions, ARRAY[]::text[]) AS permissions
    FROM users u
    LEFT JOIN LATERAL (
      SELECT json_agg(role_row ORDER BY role_row.priority DESC) AS roles
      FROM (
        SELECT DISTINCT
          r.id,
          r.name,
          r.display_name,
          r.description,
          r.priority
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = u.id
          AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
          AND r.is_active = TRUE
      ) AS role_row
    ) AS role_data ON TRUE
    LEFT JOIN LATERAL (
      SELECT array_agg(DISTINCT v.permission ORDER BY v.permission) AS permissions
      FROM vw_user_effective_permissions v
      WHERE v.user_id = u.id
    ) AS permission_data ON TRUE
    WHERE u.username = $1 OR u.email = $1
    LIMIT 1
  `;

  const result = await pool.query(query, [usernameOrEmail]);
  if (result.rows.length === 0) {
    return null;
  }

  const user = result.rows[0];
  const roles = Array.isArray(user.roles) ? user.roles : [];
  const permissions = Array.isArray(user.permissions) ? user.permissions : [];
  const roleNames = roles.map((role) => role.name);

  return {
    ...user,
    roles,
    permissions,
    roleNames,
    isSuperadmin: roleNames.includes('superadmin'),
    canUpdateUsers: permissions.includes('users:update') || permissions.includes('users:manage'),
    canManageRoles: permissions.includes('users:manage'),
  };
}

function hasPermission(user, permissionName) {
  return Array.isArray(user?.permissions) && user.permissions.includes(permissionName);
}

function requireSuperadmin(req, res, next) {
  if (!req.currentUser?.isSuperadmin) {
    return res.status(403).json({ error: 'Forbidden: superadmin access is required' });
  }

  next();
}

async function attachCurrentUser(req, res, next) {
  try {
    const username = req.headers['x-user-name'];

    if (!username) {
      return res.status(401).json({ error: 'Unauthorized: missing X-User-Name header' });
    }

    const currentUser = await getUserAuthorizationContext(username);

    if (!currentUser) {
      return res.status(403).json({ error: `Forbidden: user ${username} is not registered` });
    }

    if (currentUser.status !== 'active') {
      return res.status(403).json({
        error: `Forbidden: user account is not active (status: ${currentUser.status})`,
      });
    }

    req.currentUser = currentUser;
    next();
  } catch (error) {
    console.error('Authorization lookup failed:', error);
    res.status(500).json({ error: 'Server error during authorization lookup' });
  }
}

module.exports = {
  attachCurrentUser,
  getUserAuthorizationContext,
  hasPermission,
  requireSuperadmin,
};
