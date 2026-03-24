const { pool } = require('../config/db');
const { hasPermission } = require('../middlewares/authz');

exports.getAllUsers = async (req, res) => {
  try {
    const result = await pool.query(`
      SELECT u.id, u.uuid, u.username, u.email, u.display_name, u.status, u.created_at, u.last_login_at,
             json_agg(json_build_object('id', r.id, 'name', r.name, 'display_name', r.display_name)) FILTER (WHERE r.id IS NOT NULL) as roles
      FROM users u
      LEFT JOIN user_roles ur ON u.id = ur.user_id
      LEFT JOIN roles r ON ur.role_id = r.id
      GROUP BY u.id
      ORDER BY u.created_at DESC
    `);
    res.json(result.rows);
  } catch (err) {
    console.error('Error fetching users:', err);
    res.status(500).json({ error: 'Server error fetching users' });
  }
};

exports.getUser = async (req, res) => {
  try {
    const { id } = req.params;
    const result = await pool.query('SELECT * FROM users WHERE id = $1', [id]);
    if (result.rows.length === 0) return res.status(404).json({ error: 'User not found' });
    res.json(result.rows[0]);
  } catch (err) {
    console.error('Error fetching user:', err);
    res.status(500).json({ error: 'Server error' });
  }
};

exports.updateUser = async (req, res) => {
  const client = await pool.connect();
  try {
    const { id } = req.params;
    const { status, role_ids } = req.body;
    const currentUser = req.currentUser;
    const canUpdateUsers = hasPermission(currentUser, 'users:update') || hasPermission(currentUser, 'users:manage');
    const canManageRoles = hasPermission(currentUser, 'users:manage');
    const wantsStatusUpdate = typeof status === 'string' && status.length > 0;
    const wantsRoleUpdate = Array.isArray(role_ids);

    if (wantsStatusUpdate && !canUpdateUsers) {
      return res.status(403).json({ error: 'Forbidden: you do not have permission to update users' });
    }

    if (wantsRoleUpdate && !canManageRoles) {
      return res.status(403).json({ error: 'Forbidden: only role managers can update roles' });
    }

    await client.query('BEGIN');

    // Update status if provided
    if (wantsStatusUpdate) {
      await client.query('UPDATE users SET status = $1 WHERE id = $2', [status, id]);
    }

    // Update roles if provided
    if (wantsRoleUpdate) {
      const normalizedRoleIds = [...new Set(role_ids.map((roleId) => Number(roleId)))];

      if (normalizedRoleIds.some((roleId) => !Number.isInteger(roleId) || roleId <= 0)) {
        await client.query('ROLLBACK');
        return res.status(400).json({ error: 'Invalid role_ids payload' });
      }

      const validRolesResult = normalizedRoleIds.length > 0
        ? await client.query(
          'SELECT id, name FROM roles WHERE id = ANY($1::int[]) AND is_active = TRUE',
          [normalizedRoleIds]
        )
        : { rows: [] };

      if (validRolesResult.rows.length !== normalizedRoleIds.length) {
        await client.query('ROLLBACK');
        return res.status(400).json({ error: 'One or more provided roles are invalid or inactive' });
      }

      const currentRolesResult = await client.query(`
        SELECT r.id, r.name
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = $1
          AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
      `, [id]);

      const currentRoleNames = currentRolesResult.rows.map((role) => role.name);
      const nextRoleNames = validRolesResult.rows.map((role) => role.name);
      const isRemovingSuperadmin = currentRoleNames.includes('superadmin') && !nextRoleNames.includes('superadmin');

      if (isRemovingSuperadmin) {
        const remainingSuperadminsResult = await client.query(`
          SELECT COUNT(DISTINCT ur.user_id) AS count
          FROM user_roles ur
          JOIN roles r ON r.id = ur.role_id
          JOIN users u ON u.id = ur.user_id
          WHERE r.name = 'superadmin'
            AND ur.user_id <> $1
            AND u.status = 'active'
            AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
        `, [id]);

        if (Number(remainingSuperadminsResult.rows[0]?.count || 0) === 0) {
          await client.query('ROLLBACK');
          return res.status(400).json({ error: 'Cannot remove the last active superadmin role' });
        }
      }

      await client.query('DELETE FROM user_roles WHERE user_id = $1', [id]);

      if (normalizedRoleIds.length > 0) {
        await client.query(`
          INSERT INTO user_roles (user_id, role_id, granted_by)
          SELECT $1, UNNEST($2::int[]), $3
        `, [id, normalizedRoleIds, currentUser.id]);
      }
    }

    await client.query('COMMIT');
    res.json({ success: true, message: 'User updated successfully' });
  } catch (err) {
    await client.query('ROLLBACK');
    console.error('Error updating user:', err);
    res.status(500).json({ error: 'Server error updating user' });
  } finally {
    client.release();
  }
};
