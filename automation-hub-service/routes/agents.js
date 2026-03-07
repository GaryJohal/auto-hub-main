const express = require('express');
const router = express.Router();
const agentsController = require('../controllers/agents');
const configsController = require('../controllers/agentConfigs');

// --- Agent Core ---

// GET all agents
router.get('/', agentsController.getAllAgents);

// POST create new agent
router.post('/', agentsController.createAgent);

// PUT (update) an agent configuration
router.put('/:id', agentsController.updateAgent);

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
