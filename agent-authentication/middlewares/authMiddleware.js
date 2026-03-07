const { pool } = require('../config/db');

async function authorizeAndEnrich(req, res, next) {
    // 1. Check authentication (bypassed in dev if header is provided)
    // if (!req.isAuthenticated()) {
    //   return res.status(401).json({ error: 'Unauthorized' });
    // }
    
    // For local dev simulation, fall back to headers if session user is missing
    const username = (req.user && req.user.username) || req.headers['x-user-name'];
    
    if (!username) {
         return res.status(401).json({ error: 'Unauthorized (No Session or Header found)' });
    }

    // 2. Extract target agent
    const targetAgent = req.headers['x-agent-name'];
    if (!targetAgent) {
        return res.status(400).json({ error: 'Missing required header: x-agent-name' });
    }

    // 3. Query Postgres to validate they exist and have roles
    // In a real implementation, you'd ALSO check if they have permission to access `targetAgent`
    try {
        const query = "SELECT id, username, status FROM users WHERE username = $1 OR email = $1";
        const result = await pool.query(query, [username]);
        
        if (result.rows.length === 0) {
            return res.status(403).json({ error: `Forbidden: User ${username} not registered in PG` });
        }
        
        const dbUser = result.rows[0];
        if (dbUser.status !== 'active') {
            return res.status(403).json({ error: `Forbidden: User account is locked or deactivated (Status: ${dbUser.status})` });
        }
        
        // Inject validated username into headers for the backend service to consume
        req.headers['X-User-Name'] = dbUser.username;
        next();
    } catch (error) {
        console.error("RBAC Validation Error:", error);
        res.status(500).json({ error: 'Internal Gateway Error' });
    }
}

module.exports = { authorizeAndEnrich };
