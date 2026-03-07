# Automation Hub

Automation Hub is a microservices-based platform designed to manage and orchestrate various agent modules and provide a centralized dashboard, Role-Based Access Control (RBAC), and authentication.

## Project Structure

The project relies on a Docker Compose setup, with the following core components:

* **db (PostgreSQL)**: Central database (`agent_rbac`) storing users, roles, permissions, and agent configurations.
* **caddy**: Reverse proxy that routes traffic to the UI and APIs.
* **ui**: The React frontend dashboard for Automation Hub where users manage and launch agents.
* **agent-authentication**: The Modular Agent Authentication Gateway. It handles Single Sign-On (SSO), maintains session state, enforces RBAC, and acts as a dynamic reverse proxy (`/api/proxy`) to route API calls to specific agent containers.
* **automation-hub-service**: The core backend administrative API for creating and managing agent records, user roles, and configurations.
* **Agent Modules**: e.g., `agent-client-analyzer`, `agent-digital-qbr`. These are standalone microservices (agents) executing specialized logic.

## Creating a New Agent

To build and integrate a new agent into the Automation Hub, follow these three main steps:

### 1. Adding the Agent to the Directory
1. **Create a Directory**: Create a new folder at the project root for your agent (e.g., `agent-my-new-bot`).
2. **Setup your Service**: Add your service code (Python, Node.js, etc.) and a `Dockerfile` to build it.
3. **Update `docker-compose.yml`**: Define your new service in the `docker-compose.yml` file.
   * Ensure the `container_name` matches your service name (e.g., `agent_my_new_bot_service`).
   * Attach it to the `agent-net` network.
   * Add any necessary environment variables (e.g., DB credentials if your agent needs direct access).
   * Example:
     ```yaml
     agent-my-new-bot:
       build:
         context: ./agent-my-new-bot
         dockerfile: Dockerfile
       container_name: agent_my_new_bot_service
       networks:
         - agent-net
     ```

### 2. Authentication Service Integration (Proxy Routing)
The **agent-authentication** service uses a dynamic proxy to securely route API requests from the frontend to your agent container.

* When making API calls from the UI to your new agent, use the `createAgentClient(agentName)` utility in the frontend.
* The proxy requires the `X-Agent-Name` HTTP header. The value must exactly match your target Compose service name (e.g. `X-Agent-Name: agent-my-new-bot`).
* Requests directed to `/api/proxy/...` with the valid `X-Agent-Name` header will automatically pass through the Authentication Guard (RBAC) and funnel to your new agent container.

### 3. Registering the Agent through the UI
Once your agent is running, it must be registered in the Automation Hub database via the UI to be accessible to users.

1. Open the UI dashboard and navigate to the **Registered Agents** page.
2. Click the **Register New Agent** button.
3. In the registration modal, fill out the details:
   * **Agent Configuration Key Name**: **Must** match the exact internal route name/service name you used (e.g., `agent-my-new-bot`).
   * **Description**: A short outline of what your agent does.
   * **Tags**: Comma-separated tags (e.g., `AI, Reporting, Beta`).
4. Click **Register Agent**.

Your new agent will now be visible on the dashboard, and authenticated users can launch and configure it.
