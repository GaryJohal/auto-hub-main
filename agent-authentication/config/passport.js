const passport = require('passport');
const MicrosoftStrategy = require('passport-microsoft').Strategy;
const { pool } = require('./db');
require('dotenv').config();

passport.use(new MicrosoftStrategy({
    clientID: process.env.MICROSOFT_CLIENT_ID,
    clientSecret: process.env.MICROSOFT_CLIENT_SECRET,
    callbackURL: process.env.MICROSOFT_CALLBACK_URL,
    scope: ['user.read'],
    tenant: process.env.MICROSOFT_TENANT_ID || 'common',
  },
  async function(accessToken, refreshToken, profile, done) {
    try {
      const email = profile.emails && profile.emails.length > 0 ? profile.emails[0].value : profile._json?.userPrincipalName || profile.displayName;
      const username = email;
      const azureOid = profile.id;
      const tenantId = process.env.MICROSOFT_TENANT_ID || 'common';

      // 1. Check if user already exists
      const userResult = await pool.query('SELECT id, uuid, username, email FROM users WHERE azure_oid = $1 OR username = $2', [azureOid, username]);
      let dbUser;

      if (userResult.rows.length === 0) {
        // 2. User does not exist, insert them
        const insertUserQuery = `
          INSERT INTO users (username, email, display_name, azure_oid, azure_tenant_id, azure_upn)
          VALUES ($1, $2, $3, $4, $5, $6)
          RETURNING id, uuid, username, email
        `;
        const insertResult = await pool.query(insertUserQuery, [
          username, 
          email, 
          profile.displayName, 
          azureOid, 
          tenantId, 
          profile._json?.userPrincipalName || email
        ]);
        dbUser = insertResult.rows[0];

        // 3. Assign the default 'user' role
        const assignRoleQuery = `
          INSERT INTO user_roles (user_id, role_id)
          SELECT $1, id FROM roles WHERE name = 'user'
        `;
        await pool.query(assignRoleQuery, [dbUser.id]);
        console.log(`[SSO] Dynamically provisioned new user: ${username}`);
      } else {
        dbUser = userResult.rows[0];
        
        // Optionally update last_login_at here
        await pool.query('UPDATE users SET last_login_at = NOW(), login_count = login_count + 1 WHERE id = $1', [dbUser.id]);
        
        console.log(`[SSO] Existing user logged in: ${username}`);
      }

      // Format the session user object
      const user = {
        id: dbUser.id,
        uuid: dbUser.uuid,
        username: dbUser.username,
        email: dbUser.email,
        displayName: profile.displayName,
        msalId: azureOid
      };

      return done(null, user);
    } catch (error) {
      console.error("SSO DB Verification/Sync Error:", error);
      return done(error, null);
    }
  }
));

passport.serializeUser((user, done) => done(null, user));
passport.deserializeUser((user, done) => done(null, user));

module.exports = passport;
