const express = require('express');
const passport = require('../config/passport');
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

router.get('/me', (req, res) => {
  if (req.isAuthenticated()) {
    res.json(req.user);
  } else {
    res.status(401).json({ message: "Not authenticated" });
  }
});

module.exports = router;
