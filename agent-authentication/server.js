const express = require('express');
const session = require('express-session');
const passport = require('./config/passport');
const authRoutes = require('./routes/authRoutes');
const { authorizeAndEnrich } = require('./middlewares/authMiddleware');
const { dynamicProxy } = require('./middlewares/proxyMiddleware');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 4000;

// Trust the reverse proxy (Caddy) so secure cookies and redirects work behind HTTPS
app.set('trust proxy', 1);

// Body parser must be applied BEFORE the proxy, but http-proxy-middleware 
// requires the raw body to proxy correctly. We apply express.json() only globally mapping to non-proxy routes if needed.
// For safety, we only parse URL encoded and sessions here globally. 
app.use(session({
  secret: process.env.SESSION_SECRET || 'secret',
  resave: false,
  saveUninitialized: false,
  cookie: {
    secure: 'auto',
    sameSite: 'lax',
    httpOnly: true
  }
}));

// Initialize Passport
app.use(passport.initialize());
app.use(passport.session());

// Mount the Auth (SSO) specific endpoints
app.use('/api/auth', authRoutes);

// --- Dynamic Reverse Proxy Route ---
// Any request hitting `/api/proxy/*` must provide `X-Agent-Name` header.
// It will pass through the RBAC/Auth Guard, then dynamically funnel to the container.
// Using explicit path to avoid express.json() conflicts with proxying bodies.
app.use('/api/proxy', authorizeAndEnrich, dynamicProxy);

// Basic health check for container liveness
app.get('/api/health', (req, res) => res.json({ status: 'Gateway OK (Modular)' }));

app.listen(PORT, () => {
  console.log(`Modular Agent Authentication Gateway running on port ${PORT}`);
});
