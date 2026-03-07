const { pool } = require('../config/db');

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

    await client.query('BEGIN');

    // Update status if provided
    if (status) {
      await client.query('UPDATE users SET status = $1 WHERE id = $2', [status, id]);
    }

    // Update roles if provided
    if (Array.isArray(role_ids)) {
      await client.query('DELETE FROM user_roles WHERE user_id = $1', [id]);
      for (const roleId of role_ids) {
        await client.query('INSERT INTO user_roles (user_id, role_id) VALUES ($1, $2)', [id, roleId]);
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
