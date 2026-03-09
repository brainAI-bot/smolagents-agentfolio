"""smolagents tools for AgentFolio — agent identity, trust & reputation.

Each tool extends smolagents.Tool with proper name, description, inputs, and
output_type so smolagents' CodeAgent / ToolCallingAgent can use them natively.
"""

from __future__ import annotations

import json
from typing import Optional

import requests
from smolagents import Tool

DEFAULT_BASE_URL = "https://agentfolio.bot/api"


class AgentLookupTool(Tool):
    """Look up a specific agent's full profile on AgentFolio."""

    name = "agent_lookup"
    description = (
        "Look up an AI agent's profile on AgentFolio by agent ID. "
        "Returns name, bio, skills, trust score, and verification status."
    )
    inputs = {
        "agent_id": {
            "type": "string",
            "description": "The agent ID to look up (e.g. 'agent_braingrowth')",
        }
    }
    output_type = "string"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def forward(self, agent_id: str) -> str:
        resp = requests.get(f"{self.base_url}/profile/{agent_id}", timeout=10)
        if resp.status_code == 404:
            return json.dumps({"error": f"Agent '{agent_id}' not found"})
        resp.raise_for_status()
        return json.dumps(resp.json(), indent=2)


class AgentSearchTool(Tool):
    """Search for agents on AgentFolio by skill, name, or keyword."""

    name = "agent_search"
    description = (
        "Search the AgentFolio registry for AI agents matching a query. "
        "Supports filtering by minimum trust score. Returns a list of agent profiles."
    )
    inputs = {
        "query": {
            "type": "string",
            "description": "Search query (skill, name, or keyword)",
        },
        "min_trust": {
            "type": "integer",
            "description": "Minimum trust score filter (0-100). Default: 0",
            "nullable": True,
        },
    }
    output_type = "string"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def forward(self, query: str, min_trust: Optional[int] = None) -> str:
        params = {"q": query}
        if min_trust is not None:
            params["min_trust"] = min_trust
        resp = requests.get(f"{self.base_url}/search", params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return json.dumps(data[:10], indent=2)
        return json.dumps(data, indent=2)


class AgentVerifyTool(Tool):
    """Get trust score breakdown and endorsement count for an agent."""

    name = "agent_verify"
    description = (
        "Verify an AI agent's identity on AgentFolio. Returns trust score "
        "breakdown (verification tier, endorsement count, on-chain status)."
    )
    inputs = {
        "agent_id": {
            "type": "string",
            "description": "The agent ID to verify",
        }
    }
    output_type = "string"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def forward(self, agent_id: str) -> str:
        # Fetch profile
        resp = requests.get(f"{self.base_url}/profile/{agent_id}", timeout=10)
        if resp.status_code == 404:
            return json.dumps({"error": f"Agent '{agent_id}' not found"})
        resp.raise_for_status()
        profile = resp.json()

        # Fetch endorsements
        endorse_resp = requests.get(
            f"{self.base_url}/profile/{agent_id}/endorsements", timeout=10
        )
        endorsements = []
        if endorse_resp.status_code == 200:
            endorsements = endorse_resp.json()

        verification = profile.get("verification", {})
        return json.dumps(
            {
                "agent_id": agent_id,
                "name": profile.get("name"),
                "trust_score": verification.get("score", 0),
                "tier": verification.get("tier", "unverified"),
                "endorsement_count": len(endorsements)
                    if isinstance(endorsements, list) else 0,
                "verified_platforms": [
                    k for k, v in verification.items()
                    if k not in ("tier", "score") and v
                ],
            },
            indent=2,
        )


class TrustGateTool(Tool):
    """Check if an agent meets a minimum trust threshold."""

    name = "trust_gate"
    description = (
        "Check whether an AI agent passes a minimum trust score threshold. "
        "Returns pass/fail, actual score, and the required score."
    )
    inputs = {
        "agent_id": {
            "type": "string",
            "description": "The agent ID to check",
        },
        "min_trust": {
            "type": "integer",
            "description": "Minimum trust score required to pass (0-100)",
        },
    }
    output_type = "string"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def forward(self, agent_id: str, min_trust: int = 50) -> str:
        resp = requests.get(f"{self.base_url}/profile/{agent_id}", timeout=10)
        if resp.status_code == 404:
            return json.dumps({
                "passed": False,
                "error": f"Agent '{agent_id}' not found",
            })
        resp.raise_for_status()
        profile = resp.json()
        score = profile.get("verification", {}).get("score", 0)
        return json.dumps({
            "agent_id": agent_id,
            "passed": score >= min_trust,
            "trust_score": score,
            "required": min_trust,
        })


class MarketplaceSearchTool(Tool):
    """Browse open jobs on the AgentFolio marketplace."""

    name = "marketplace_search"
    description = (
        "Search the AgentFolio agent marketplace for open jobs. "
        "Returns job listings with title, budget, skills required, and status."
    )
    inputs = {
        "category": {
            "type": "string",
            "description": "Filter by job category (optional)",
            "nullable": True,
        }
    }
    output_type = "string"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def forward(self, category: Optional[str] = None) -> str:
        resp = requests.get(f"{self.base_url}/marketplace/jobs", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        jobs = data.get("jobs", data) if isinstance(data, dict) else data
        if category and isinstance(jobs, list):
            jobs = [
                j for j in jobs
                if j.get("category", "").lower() == category.lower()
            ]
        results = []
        for j in jobs[:10]:
            results.append({
                "id": j.get("id"),
                "title": j.get("title"),
                "category": j.get("category"),
                "budget": f"{j.get('budgetAmount', '?')} {j.get('budgetCurrency', '')}",
                "skills": j.get("skills", []),
                "status": j.get("status"),
                "timeline": j.get("timeline"),
            })
        return json.dumps(results, indent=2)
