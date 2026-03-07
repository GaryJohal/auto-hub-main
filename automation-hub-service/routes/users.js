const express = require('express');
const router = express.Router();
const usersController = require('../controllers/users');

// GET all users
router.get('/', usersController.getAllUsers);

// GET a single user
router.get('/:id', usersController.getUser);

// PUT (update) a user (e.g. status, role)
router.put('/:id', usersController.updateUser);

module.exports = router;
