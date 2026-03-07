const express = require('express');
const app = express();
const port = 3000;

app.get('/', (req, res) => {
  res.json({ message: 'Hello from Node Agent', db_host: process.env.DB_HOST });
});

app.listen(port, () => {
  console.log(`Node agent running on port ${port}`);
});
