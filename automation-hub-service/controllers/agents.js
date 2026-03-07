const { pool } = require('../config/db');

exports.getAllAgents = async (req, res) => {
  try {
    const result = await pool.query('SELECT * FROM agents ORDER BY created_at DESC');
    res.json(result.rows);
  } catch (err) {
    console.error('Error fetching agents:', err);
    res.status(500).json({ error: 'Server error fetching agents' });
  }
};

exports.createAgent = async (req, res) => {
  try {
    const { name, display_name, description, icon, version, tags, status } = req.body;
    
    // Validate required fields
    if (!name) {
      return res.status(400).json({ error: 'Agent name is required' });
    }

    const insertQuery = `
      INSERT INTO agents (name, display_name, description, icon, version, tags, status)
      VALUES ($1, $2, $3, $4, $5, $6, $7)
      RETURNING *
    `;
    
    const result = await pool.query(insertQuery, [
      name, 
      display_name || name, 
      description || '', 
      icon || null,
      version || '1.0.0',
      tags || [],
      status || 'In Development'
    ]);

    res.status(201).json(result.rows[0]);
  } catch (err) {
    console.error('Error creating agent:', err);
    // Unique constraint violation (e.g. name exists)
    if (err.code === '23505') {
      return res.status(409).json({ error: 'Agent name already exists' });
    }
    res.status(500).json({ error: 'Server error creating agent' });
  }
};

exports.updateAgent = async (req, res) => {
  try {
    const { id } = req.params;
    const { display_name, description, is_active, icon, status, version, tags } = req.body;
    
    const updateQuery = `
      UPDATE agents
      SET display_name = COALESCE($1, display_name),
          description = COALESCE($2, description),
          is_active = COALESCE($3, is_active),
          icon = COALESCE($4, icon),
          status = COALESCE($5, status),
          version = COALESCE($6, version),
          tags = COALESCE($7, tags)
      WHERE id = $8
      RETURNING *
    `;

    const result = await pool.query(updateQuery, [
      display_name, description, is_active, icon, status, version, tags, id
    ]);

    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'Agent not found' });
    }

    res.json(result.rows[0]);
  } catch (err) {
    console.error('Error updating agent:', err);
    res.status(500).json({ error: 'Server error updating agent' });
  }
};
