const { createProxyMiddleware } = require('http-proxy-middleware');

// Define known healthy agents and their internal docker resolution
const REGISTERED_AGENTS = {
    'agent-client-analyzer': 'http://agent-client-analyzer:8000',
    'agent-digital-qbr': 'http://agent-digital-qbr:8001',
    'agent-project-manager': 'http://agent-project-manager:8002',
    'agent-digital-qa': 'http://agent-digital-qa:8003',
    'agent-ai-assisted-ts': 'http://agent-ai-assisted-ts:8004',
    'automation-hub-service': 'http://automation-hub-service:4001'
};

const dynamicProxy = createProxyMiddleware({
    // We provide a dummy target because the router function will dynamically override it
    target: 'http://localhost', 
    changeOrigin: true,
    router: function(req) {
        // The authorizeAndEnrich middleware guarantees this header exists at this point
        const targetAgentName = req.headers['x-agent-name'];
        const backendTarget = REGISTERED_AGENTS[targetAgentName];
        
        if (!backendTarget) {
            console.error(`Attempted proxy to unknown agent: ${targetAgentName}`);
            // By returning a bad target, http-proxy-middleware will throw, which we catch. 
            // In a real app we'd throw an error earlier, but this is a simple dynamic router
            return 'http://unknown-agent'; 
        }
        
        return backendTarget;
    },
    pathRewrite: (path, req) => {
        // Strip the '/api/proxy' portion to send the raw path to the agent
        // Example: frontend calls `/api/proxy/data-sources/` -> backend agent receives `/data-sources/`
        return path.replace('/api/proxy', '');
    },
    onError: (err, req, res) => {
        console.error("Proxy Error:", err.message);
        res.status(502).json({ error: 'Bad Gateway: Could not reach target agent' });
    }
});

module.exports = { dynamicProxy, REGISTERED_AGENTS };
