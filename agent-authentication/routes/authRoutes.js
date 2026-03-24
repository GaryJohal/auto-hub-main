const express = require('express');
const passport = require('../config/passport');
const { getUserAccessProfile } = require('../services/userAccess');
const router = express.Router();

router.get('/microsoft', passport.authenticate('microsoft'));

router.get('/microsoft/callback', 
  passport.authenticate('microsoft', { failureRedirect: '/login' }),
  (req, res) => {
    // Successful authentication, redirect to frontend UI
    res.redirect('/');
  }
);

router.get('/logout', (req, res) => {
  req.logout((err) => {
    res.redirect('/');
  });
});

router.get('/me', async (req, res) => {
  if (!req.isAuthenticated()) {
    return res.status(401).json({ message: 'Not authenticated' });
  }

  try {
    const accessProfile = await getUserAccessProfile(req.user.username || req.user.email);

    if (!accessProfile) {
      return res.status(403).json({ message: 'Authenticated user is not registered in the database' });
    }

    if (accessProfile.status !== 'active') {
      return res.status(403).json({ message: `User account is not active (status: ${accessProfile.status})` });
    }

    res.json({
      ...req.user,
      displayName: req.user.displayName || accessProfile.display_name || req.user.username,
      roles: accessProfile.roles,
      roleNames: accessProfile.roleNames,
      permissions: accessProfile.permissions,
      canUpdateUsers: accessProfile.canUpdateUsers,
      canManageRoles: accessProfile.canManageRoles,
      isSuperadmin: accessProfile.isSuperadmin,
      status: accessProfile.status,
    });
  } catch (error) {
    console.error('Error building current user profile:', error);
    res.status(500).json({ message: 'Failed to load current user profile' });
  }
});

module.exports = router;
