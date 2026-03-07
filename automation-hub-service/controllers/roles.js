const { pool } = require('../config/db');

exports.getAllRoles = async (req, res) => {
  try {
    const result = await pool.query('SELECT * FROM roles ORDER BY priority DESC');
    res.json(result.rows);
  } catch (err) {
    console.error('Error fetching roles:', err);
    res.status(500).json({ error: 'Server error fetching roles' });
  }
};

exports.getAllPermissions = async (req, res) => {
  try {
    const result = await pool.query(`
      SELECT p.*, c.name as category_name
      FROM permissions p
      LEFT JOIN permission_categories c ON p.category_id = c.id
      ORDER BY c.name, p.name
    `);
    res.json(result.rows);
  } catch (err) {
    console.error('Error fetching permissions:', err);
    res.status(500).json({ error: 'Server error fetching permissions' });
  }
};
