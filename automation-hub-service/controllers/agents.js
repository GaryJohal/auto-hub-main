const { pool } = require('../config/db');

function normalizeTags(tags) {
  if (!Array.isArray(tags)) {
    return [];
  }

  return tags
    .map((tag) => (typeof tag === 'string' ? tag.trim() : ''))
    .filter(Boolean);
}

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
    const normalizedName = typeof name === 'string' ? name.trim() : '';
    const normalizedDisplayName = typeof display_name === 'string' ? display_name.trim() : '';
    const normalizedDescription = typeof description === 'string' ? description.trim() : '';
    const normalizedTags = normalizeTags(tags);
    
    // Validate required fields
    if (!normalizedName) {
      return res.status(400).json({ error: 'Agent name is required' });
    }

    const insertQuery = `
      INSERT INTO agents (name, display_name, description, icon, version, tags, status, created_by)
      VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
      RETURNING *
    `;
    
    const result = await pool.query(insertQuery, [
      normalizedName,
      normalizedDisplayName || normalizedName,
      normalizedDescription,
      icon || null,
      version || '1.0.0',
      normalizedTags,
      status || 'In Development',
      req.currentUser.id,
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
    const { name, display_name, description, status, tags } = req.body;
    const normalizedName = typeof name === 'string' ? name.trim() : null;
    const normalizedDisplayName = typeof display_name === 'string' ? display_name.trim() : null;
    const normalizedDescription = typeof description === 'string' ? description.trim() : null;
    const normalizedTags = Array.isArray(tags) ? normalizeTags(tags) : null;

    if (normalizedName !== null && !normalizedName) {
      return res.status(400).json({ error: 'Agent name is required' });
    }
    
    const updateQuery = `
      UPDATE agents
      SET name = COALESCE($1, name),
          display_name = COALESCE($2, display_name),
          description = COALESCE($3, description),
          status = COALESCE($4, status),
          tags = COALESCE($5, tags)
      WHERE id = $6
      RETURNING *
    `;

    const result = await pool.query(updateQuery, [
      normalizedName,
      normalizedDisplayName,
      normalizedDescription,
      status || null,
      normalizedTags,
      id,
    ]);

    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'Agent not found' });
    }

    res.json(result.rows[0]);
  } catch (err) {
    console.error('Error updating agent:', err);
    if (err.code === '23505') {
      return res.status(409).json({ error: 'Agent name already exists' });
    }
    res.status(500).json({ error: 'Server error updating agent' });
  }
};

exports.deleteAgent = async (req, res) => {
  try {
    const { id } = req.params;
    const result = await pool.query('DELETE FROM agents WHERE id = $1 RETURNING id', [id]);

    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'Agent not found' });
    }

    res.json({ success: true, message: 'Agent deleted successfully' });
  } catch (err) {
    console.error('Error deleting agent:', err);
    res.status(500).json({ error: 'Server error deleting agent' });
  }
};
