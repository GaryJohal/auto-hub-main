const express = require('express');
const router = express.Router();
const rolesController = require('../controllers/roles');

// GET all roles
router.get('/', rolesController.getAllRoles);

// GET all permissions
router.get('/permissions', rolesController.getAllPermissions);

module.exports = router;
