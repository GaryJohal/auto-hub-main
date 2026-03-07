const { createProxyMiddleware } = require('http-proxy-middleware');
const express = require('express');
const app = express();

const dynamicProxy = createProxyMiddleware({
    target: 'http://localhost:9999', 
    changeOrigin: true,
    router: function(req) {
        console.log("ROUTER FUNCTION CALLED, target agent:", req.headers['x-agent-name']);
        return 'http://example.com';
    },
    pathRewrite: (path, req) => {
        console.log("PATH REWRITE CALLED, path:", path);
        return path;
    }
});

app.use('/test', dynamicProxy);

const server = app.listen(8888, () => {
    console.log("Test server running on 8888");
    
    // Make a test request to itself
    fetch('http://localhost:8888/test', {
        headers: { 'x-agent-name': 'my-agent' }
    }).then(r => console.log("Status:", r.status)).then(() => process.exit(0));
});
