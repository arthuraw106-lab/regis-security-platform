#!/usr/bin/env python3
"""
REGIS Load Test Script
Uses locust for distributed load testing against API endpoints.
"""

import os
import random
from locust import HttpUser, task, between, events
from locust.runners import MasterRunner


class RegisApiUser(HttpUser):
    """Simulates a REGIS API user."""
    
    wait_time = between(1, 3)
    
    def on_start(self):
        """Authenticate and get JWT token."""
        self.token = None
        self.project_id = None
        
        # Try to login or create test user
        response = self.client.post("/api/v1/auth/login", json={
            "email": f"loadtest_{random.randint(1, 1000)}@regis.test",
            "password": "LoadTest123!"
        })
        
        if response.status_code == 200:
            self.token = response.json().get("access_token")
            self.headers = {"Authorization": f"Bearer {self.token}"}
            
            # Create a test project
            proj_response = self.client.post(
                "/api/v1/projects",
                json={"name": f"LoadTest Project {random.randint(1, 10000)}"},
                headers=self.headers
            )
            if proj_response.status_code == 201:
                self.project_id = proj_response.json().get("id")
        else:
            # Try registration
            reg_response = self.client.post("/api/v1/auth/register", json={
                "email": f"loadtest_{random.randint(1, 1000)}@regis.test",
                "password": "LoadTest123!",
                "full_name": "Load Test User"
            })
            if reg_response.status_code == 201:
                self.token = reg_response.json().get("access_token")
                self.headers = {"Authorization": f"Bearer {self.token}"}
    
    @task(10)
    def health_check(self):
        """Health check endpoint."""
        self.client.get("/api/v1/health", name="/health")
    
    @task(5)
    def list_projects(self):
        """List projects."""
        if self.token:
            self.client.get("/api/v1/projects", headers=self.headers, name="/projects")
    
    @task(3)
    def create_task(self):
        """Create a task."""
        if self.token and self.project_id:
            self.client.post(
                f"/api/v1/projects/{self.project_id}/tasks",
                json={
                    "title": f"Load test task {random.randint(1, 100000)}",
                    "description": "Automated load test task",
                    "kind": "chat",
                    "priority": random.randint(1, 5)
                },
                headers=self.headers,
                name="/projects/{id}/tasks (POST)"
            )
    
    @task(5)
    def list_tasks(self):
        """List tasks."""
        if self.token and self.project_id:
            self.client.get(
                f"/api/v1/projects/{self.project_id}/tasks",
                headers=self.headers,
                name="/projects/{id}/tasks (GET)"
            )
    
    @task(2)
    def create_api_key(self):
        """Create API key."""
        if self.token:
            self.client.post(
                "/api/v1/api-keys",
                json={"name": f"LoadTest Key {random.randint(1, 10000)}", "scopes": ["tasks:read"]},
                headers=self.headers,
                name="/api-keys (POST)"
            )
    
    @task(1)
    def stream_events(self):
        """Test WebSocket / SSE streaming."""
        if self.token:
            with self.client.get(
                "/api/v1/events/stream",
                headers=self.headers,
                catch_response=True,
                stream=True,
                name="/events/stream"
            ) as response:
                # Read a few events then close
                for i, line in enumerate(response.iter_lines()):
                    if i >= 3:
                        break


class RegisGatewayUser(HttpUser):
    """Simulates LLM Gateway traffic."""
    
    wait_time = between(2, 5)
    
    def on_start(self):
        self.token = os.getenv("GATEWAY_TEST_TOKEN", "test-gateway-token")
        self.headers = {"Authorization": f"Bearer {self.token}"}
    
    @task(3)
    def chat_completion(self):
        """Test chat completion through gateway."""
        self.client.post(
            "/api/v1/gateway/chat/completions",
            json={
                "model": "gpt-3.5-turbo",
                "messages": [{"role": "user", "content": "Hello from load test"}],
                "max_tokens": 50
            },
            headers=self.headers,
            name="/gateway/chat/completions"
        )
    
    @task(1)
    def list_models(self):
        """List available models."""
        self.client.get(
            "/api/v1/gateway/models",
            headers=self.headers,
            name="/gateway/models"
        )


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    print(f"Load test starting: {environment.runner.target_host}")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    print("Load test completed")


if __name__ == "__main__":
    import locust.main
    locust.main.main()