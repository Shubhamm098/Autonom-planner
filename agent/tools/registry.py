"""
Tool Registry & Implementations
--------------------------------
Each tool is an async callable that accepts a context dict and returns
structured data. Tools are registered by name and invoked by the executor.

Mock data is used where external APIs would normally be called — this keeps
the system runnable without paid API subscriptions while still demonstrating
realistic tool-calling architecture.
"""
from __future__ import annotations
import asyncio
import random
from datetime import datetime, timedelta
from typing import Any, Callable, Awaitable

from agent.llm_client import llm_client


# ---------------------------------------------------------------------------
# Type alias
# ---------------------------------------------------------------------------
ToolFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


# ---------------------------------------------------------------------------
# Individual Tool Implementations
# ---------------------------------------------------------------------------

async def tool_research(ctx: dict) -> dict:
    """Simulates web/knowledge-base research with realistic mock data."""
    topic = ctx.get("description", "")
    
    # Use LLM to generate realistic research findings
    messages = [
        {
            "role": "system",
            "content": (
                "You are a business research analyst. Given a topic, provide "
                "3-5 realistic, specific research findings with data points, "
                "statistics, and trends. Be concise but informative. "
                "Format as bullet points."
            ),
        },
        {"role": "user", "content": f"Research topic: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.4)
    return {"findings": content, "sources": ["Industry Reports", "Market Analysis Q4 2024", "Gartner 2025"]}


async def tool_data_analysis(ctx: dict) -> dict:
    """Generates realistic business metrics and data analysis."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a data analyst. Generate realistic business metrics, "
                "KPIs, and quantitative analysis for the given topic. "
                "Include specific numbers, percentages, growth rates. "
                "Format as structured analysis with key metrics."
            ),
        },
        {"role": "user", "content": f"Analyze data for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"analysis": content, "confidence": "high"}


async def tool_financial_calc(ctx: dict) -> dict:
    """Generates financial projections and calculations."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a financial analyst. Create realistic financial "
                "projections, ROI calculations, budget estimates, and cost-benefit "
                "analysis. Include specific dollar amounts and timeframes. "
                "Be realistic and conservative."
            ),
        },
        {"role": "user", "content": f"Financial analysis for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.2)
    return {"projections": content, "currency": "USD"}


async def tool_content_writer(ctx: dict) -> dict:
    """Writes professional business content for a given section."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a professional business writer. Write clear, concise, "
                "and compelling business content. Use professional language, "
                "active voice, and structure with paragraphs. "
                "Aim for 150-300 words."
            ),
        },
        {"role": "user", "content": f"Write professional content for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.5)
    return {"content": content}


async def tool_market_analysis(ctx: dict) -> dict:
    """Performs market sizing and competitive landscape analysis."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a market research specialist. Provide market size, "
                "growth rate, key players, market segments, and opportunities. "
                "Include TAM/SAM/SOM if relevant. Use realistic 2024-2025 data."
            ),
        },
        {"role": "user", "content": f"Market analysis for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"market_analysis": content}


async def tool_risk_assessment(ctx: dict) -> dict:
    """Identifies and categorizes business risks with mitigation strategies."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a risk management consultant. Identify 4-6 key risks "
                "(operational, financial, market, regulatory), rate their "
                "likelihood and impact (High/Medium/Low), and suggest "
                "mitigation strategies. Be specific and practical."
            ),
        },
        {"role": "user", "content": f"Risk assessment for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"risks": content}


async def tool_timeline_builder(ctx: dict) -> dict:
    """Creates a realistic project timeline with milestones."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a project manager. Create a detailed project timeline "
                "with specific phases, milestones, durations, and dependencies. "
                "Use realistic timeframes. Format clearly with phases and dates."
            ),
        },
        {"role": "user", "content": f"Create timeline for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"timeline": content}


async def tool_kpi_generator(ctx: dict) -> dict:
    """Defines success metrics and KPIs for the initiative."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a business performance consultant. Define 6-8 specific, "
                "measurable KPIs with targets, measurement methods, and review "
                "frequency. Include leading and lagging indicators."
            ),
        },
        {"role": "user", "content": f"Define KPIs for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"kpis": content}


async def tool_competitive_analysis(ctx: dict) -> dict:
    """Analyzes competitive landscape and positioning."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a competitive intelligence analyst. Identify 3-5 key "
                "competitors, their strengths/weaknesses, market positioning, "
                "and differentiation opportunities. Include a competitive matrix."
            ),
        },
        {"role": "user", "content": f"Competitive analysis for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.3)
    return {"competitive_analysis": content}


async def tool_executive_summary(ctx: dict) -> dict:
    """Synthesizes all work into a concise executive summary."""
    topic = ctx.get("description", "")
    
    messages = [
        {
            "role": "system",
            "content": (
                "You are a C-suite communication expert. Write a compelling "
                "executive summary (200-250 words) that covers: situation, "
                "opportunity/challenge, proposed solution, expected outcomes, "
                "and call to action. Write for a busy executive audience."
            ),
        },
        {"role": "user", "content": f"Write executive summary for: {topic}"},
    ]
    content = await llm_client.complete(messages=messages, temperature=0.4)
    return {"executive_summary": content}


# ---------------------------------------------------------------------------
# Tool Registry
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, ToolFn] = {
    "research": tool_research,
    "data_analysis": tool_data_analysis,
    "financial_calc": tool_financial_calc,
    "content_writer": tool_content_writer,
    "market_analysis": tool_market_analysis,
    "risk_assessment": tool_risk_assessment,
    "timeline_builder": tool_timeline_builder,
    "kpi_generator": tool_kpi_generator,
    "competitive_analysis": tool_competitive_analysis,
    "executive_summary": tool_executive_summary,
}


def get_tool(name: str) -> ToolFn:
    """Retrieve a tool by name, defaulting to content_writer if unknown."""
    return TOOL_REGISTRY.get(name, tool_content_writer)


def list_tools() -> list[str]:
    return list(TOOL_REGISTRY.keys())
