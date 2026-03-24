const express = require('express');
const router = express.Router();
const agentsController = require('../controllers/agents');
const configsController = require('../controllers/agentConfigs');
const { requireSuperadmin } = require('../middlewares/authz');

// --- Agent Core ---

// GET all agents
router.get('/', agentsController.getAllAgents);

// POST create new agent
router.post('/', requireSuperadmin, agentsController.createAgent);

// PUT (update) an agent configuration
router.put('/:id', requireSuperadmin, agentsController.updateAgent);

// DELETE an agent
router.delete('/:id', requireSuperadmin, agentsController.deleteAgent);

// --- Agent Configs ---
// GET all configs for an agent
router.get('/:id/configs', configsController.getAgentConfigs);

// POST create a new config for an agent
router.post('/:id/configs', configsController.createAgentConfig);

// PUT update an agent config
router.put('/:id/configs/:configId', configsController.updateAgentConfig);

// DELETE an agent config
router.delete('/:id/configs/:configId', configsController.deleteAgentConfig);

module.exports = router;
