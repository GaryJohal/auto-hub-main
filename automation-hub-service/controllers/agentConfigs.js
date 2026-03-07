const { pool } = require('../config/db');

exports.getAgentConfigs = async (req, res) => {
  try {
    const { id: agent_id } = req.params;
    
    const encryptionKey = process.env.DB_ENCRYPTION_KEY || 'default-insecure-key-change-me';

    // We decrypt secret values to show them in the admin UI
    const query = `
      SELECT 
        id, 
        config_key, 
        CASE 
          WHEN is_secret THEN pgp_sym_decrypt(config_value::bytea, $2) 
          ELSE config_value 
        END as config_value,
        is_secret, 
        description, 
        updated_at
      FROM agent_configs
      WHERE agent_id = $1
      ORDER BY config_key
    `;
    const result = await pool.query(query, [agent_id, encryptionKey]);
    res.json(result.rows);
  } catch (err) {
    console.error('Error fetching agent configs:', err);
    res.status(500).json({ error: 'Server error fetching agent configs' });
  }
};

exports.createAgentConfig = async (req, res) => {
  try {
    const { id: agent_id } = req.params;
    const { config_key, config_value, is_secret, description } = req.body;

    if (!config_key) {
      return res.status(400).json({ error: 'config_key is required' });
    }

    let insertQuery;
    let queryParams;

    // Use pgcrypto to encrypt if is_secret is true
    // Note: process.env.DB_ENCRYPTION_KEY must be set in .env
    const encryptionKey = process.env.DB_ENCRYPTION_KEY || 'default-insecure-key-change-me';

    if (is_secret) {
      insertQuery = `
        INSERT INTO agent_configs (agent_id, config_key, config_value, is_secret, description)
        VALUES ($1, $2, pgp_sym_encrypt($3, $4), $5, $6)
        RETURNING id, agent_id, config_key, is_secret, description, updated_at
      `;
      queryParams = [agent_id, config_key, config_value, true, encryptionKey, description || null];
    } else {
      insertQuery = `
        INSERT INTO agent_configs (agent_id, config_key, config_value, is_secret, description)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING id, agent_id, config_key, config_value, is_secret, description, updated_at
      `;
      queryParams = [agent_id, config_key, config_value, false, description || null];
    }

    const result = await pool.query(insertQuery, queryParams);
    res.status(201).json(result.rows[0]);
  } catch (err) {
    console.error('Error creating agent config:', err);
    if (err.code === '23505') {
      return res.status(409).json({ error: 'Config key already exists for this agent' });
    }
    res.status(500).json({ error: 'Server error creating agent config' });
  }
};

exports.updateAgentConfig = async (req, res) => {
  try {
    const { id: agent_id, configId } = req.params;
    const { config_value, is_secret, description } = req.body;

    const encryptionKey = process.env.DB_ENCRYPTION_KEY || 'default-insecure-key-change-me';
    let updateQuery;
    let queryParams;

    if (is_secret) {
      updateQuery = `
        UPDATE agent_configs
        SET config_value = pgp_sym_encrypt($1, $2),
            is_secret = $3,
            description = COALESCE($4, description)
        WHERE agent_id = $5 AND id = $6
        RETURNING id, agent_id, config_key, is_secret, description, updated_at
      `;
      queryParams = [config_value, encryptionKey, true, description, agent_id, configId];
    } else {
      updateQuery = `
        UPDATE agent_configs
        SET config_value = $1,
            is_secret = $2,
            description = COALESCE($3, description)
        WHERE agent_id = $4 AND id = $5
        RETURNING id, agent_id, config_key, config_value, is_secret, description, updated_at
      `;
      queryParams = [config_value, false, description, agent_id, configId];
    }

    const result = await pool.query(updateQuery, queryParams);

    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'Agent config not found' });
    }

    res.json(result.rows[0]);
  } catch (err) {
    console.error('Error updating agent config:', err);
    res.status(500).json({ error: 'Server error updating agent config' });
  }
};

exports.deleteAgentConfig = async (req, res) => {
  try {
    const { id: agent_id, configId } = req.params;
    const result = await pool.query('DELETE FROM agent_configs WHERE agent_id = $1 AND id = $2 RETURNING id', [agent_id, configId]);
    
    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'Agent config not found' });
    }
    res.json({ success: true, message: 'Config deleted successfully' });
  } catch (err) {
    console.error('Error deleting agent config:', err);
    res.status(500).json({ error: 'Server error deleting agent config' });
  }
};
