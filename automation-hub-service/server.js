const express = require('express');
const cors = require('cors');
const { attachCurrentUser } = require('./middlewares/authz');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 4001;

app.use(cors());
app.use(express.json());

// Health check
app.get('/api/hub/health', (req, res) => res.json({ status: 'Automation Hub Service OK' }));

// All hub routes expect the authenticated username injected by the gateway.
app.use('/api/hub', attachCurrentUser);

// Routes
app.use('/api/hub/users', require('./routes/users'));
app.use('/api/hub/roles', require('./routes/roles'));
app.use('/api/hub/agents', require('./routes/agents'));

app.listen(PORT, () => {
  console.log(`Automation Hub Service running on port ${PORT}`);
});
