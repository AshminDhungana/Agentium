"""
Tool Registry
"""
import asyncio
import inspect
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import create_model, Field
from typing import Literal

from backend.tools.nodriver_tool import nodriver_tool
from backend.tools.browser_tool  import BrowserTool
from backend.tools.file_tool     import FileSystemTool
from backend.tools.shell_tool    import ShellTool
from backend.tools.host_os_tool  import host_os_tool
from backend.tools.code_analyzer_tool import code_analyzer
from backend.tools.data_transform_tool import data_transform_tool
from backend.tools.embedding_tool      import embedding_tool
from backend.tools.vector_db_tool      import vector_db_tool
from backend.tools.git_tool            import git_tool
from backend.tools.http_api_tool       import http_api_tool
from backend.tools.text_editor_tool    import text_editor_tool
from backend.tools.web_search_tool     import web_search_tool
from backend.tools.deep_think_tool     import deep_think_tool
from backend.tools.ethos_tool          import ethos_tool
from backend.tools.desktop_tool  import (
    mouse_kb_tool,
    file_tool      as desktop_file_tool,
    document_tool  as desktop_doc_tool,
    browser_tool   as desktop_browser_tool,
)
from backend.tools.mcp_agent_tools import add_mcp_server, vote_on_mcp_server
from backend.tools.remote_exec_tool import execute as remote_exec_tool_execute
from backend.tools import web_fetch_tool
from backend.tools.web_crawler_tool import web_crawler_tool
from backend.tools.code_execution_tool import code_execution_tool
from backend.tools.tool_search_tool    import tool_search_tool
from backend.tools.clarification_tool import request_user_clarification as _clarification_tool
from backend.tools.task_management_tool import task_management_tool


class ToolRegistry:
    """Registry of available tools for agents."""

    # Task agents span 3xxxx-6xxxx (AgentType.TASK_AGENT). Critics are 7xxxx-9xxxx.
    # Governance tools that spawn/route work are withheld from all Task tiers to
    # prevent a Task agent from recursively spawning its own sub-org.
    TASK_TIER_PREFIXES = {"3", "4", "5", "6"}
    RESTRICTED_FOR_TASK = {"spawn_agent", "dispatch_task", "create_task"}

    def __init__(self):
        self.tools: Dict[str, Dict[str, Any]] = {}
        self._initialize_tools()

    def restricted_tools_for(self, tier: str) -> List[str]:
        """Tools withheld from a tier (anti-recursion for Task agents)."""
        prefix = (tier or "")[:1]
        if prefix in self.TASK_TIER_PREFIXES:
            return sorted(self.RESTRICTED_FOR_TASK)
        return []

    @staticmethod
    def normalize_tier(agent_id_or_tier: Optional[str]) -> Optional[str]:
        """Normalize a concrete agent ID ('30001'), digit ('3'), or mask ('3xxxx') to 'Nxxxx'.

        Returns None for empty values or the privileged internal 'system' caller.
        """
        if not agent_id_or_tier:
            return None
        value = str(agent_id_or_tier).strip()
        if not value or value.lower() == "system":
            return None
        prefix = value[0]
        if prefix.isdigit():
            return f"{prefix}xxxx"
        return value

    def is_authorized(
        self,
        name: str,
        agent_id_or_tier: Optional[str],
    ) -> Tuple[bool, Optional[str]]:
        """Check whether an agent ID or tier is authorized to invoke `name`.

        Returns (True, None) when allowed, or (False, reason) when denied.
        Only `None` (legacy internal call) and `'system'` bypass tier checks;
        an explicitly supplied empty/whitespace identifier fails closed.
        """
        tool = self.get_tool(name)
        if not tool:
            return False, f"Tool '{name}' not found"

        if agent_id_or_tier is None:
            return True, None

        raw = str(agent_id_or_tier).strip()
        if not raw:
            return False, f"Empty agent identifier is not authorized for tool '{name}'"
        if raw.lower() == "system":
            return True, None

        tier = self.normalize_tier(raw)

        if name in self.restricted_tools_for(tier):
            return False, f"Tool '{name}' is restricted for tier '{tier}'"

        authorized = tool.get("authorized_tiers", [])
        if tier not in authorized:
            return (
                False,
                f"Tier '{tier}' is not authorized to use tool '{name}' "
                f"(allowed: {authorized})",
            )
        return True, None

    def tier_denial_response(
        self,
        name: str,
        caller: Optional[str],
        reason: Optional[str],
    ) -> Dict[str, Any]:
        """Build a standardized tier authorization error response payload."""
        return {
            "status": "error",
            "error": {
                "type": "tier_authorization_error",
                "message": reason,
                "tool_name": name,
                "agent_id": caller,
                "tier": self.normalize_tier(caller),
            },
        }

    # ── Initialisation ─────────────────────────────────────────────────────────

    def _initialize_tools(self):
        """Register all built-in (non-MCP) tools."""
        from backend.tools.tool_creator_tool import tool_creator_tool
        # ══════════════════════════════════════════════════════════════════════
        # TOOL CREATOR TOOL — Head/Council agents create new tools at runtime
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="tool_creator",
            description=(
                "Let a Head or Council agent define and register a new runtime tool for "
                "itself. Accepts tool_name, description, parameters, code_template "
                "(Python, security-validated), rationale, and optional test_cases/"
                "authorized_tiers. Head-created tools auto-activate; Council-created tools "
                "enter the democratic Council vote workflow. Restricted to 0xxxx/1xxxx "
                "tiers. Full reference in backend/.agentium/skills/tool_creator/SKILL.md."
            ),
            function=tool_creator_tool.execute,
            parameters={
                "action": {
                    "type": "string",
                    "description": "create | help",
                },
                "tool_name": {
                    "type": "string",
                    "description": "Unique name for the new tool (create action)",
                },
                "description": {
                    "type": "string",
                    "description": "What the tool does (create action)",
                },
                "parameters": {
                    "type": "array",
                    "description": "List of {name, type, description, required, default} params (create action)",
                },
                "code_template": {
                    "type": "string",
                    "description": "Python code implementing the tool's execute() body (create action)",
                },
                "rationale": {
                    "type": "string",
                    "description": "Why this tool is needed (create action)",
                },
                "test_cases": {
                    "type": "array",
                    "description": "Optional list of {input, expected} test cases",
                    "optional": True,
                },
                "authorized_tiers": {
                    "type": "array",
                    "description": "Tiers allowed to call the created tool; clamped to 0xxxx/1xxxx (optional)",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        from backend.tools.skill_creator_tool import skill_creator_tool
        # ══════════════════════════════════════════════════════════════════════
        # SKILL CREATOR TOOL — Head/Council agents author new Skills at runtime
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="skill_creator",
            description=(
                "Let a Head or Council agent define and persist a new Skill (SKILL.md) "
                "at runtime. Accepts skill_name, display_name, description (50-300 chars), "
                "skill_type, domain, complexity (enums), tags, steps, validation_criteria, "
                "and optional prerequisites/examples/code_template. The skill is written to "
                "backend/.agentium/skills/<name>/ and indexed into ChromaDB, retrievable via "
                "semantic search. Restricted to 0xxxx/1xxxx tiers. Full reference in "
                "backend/.agentium/skills/skill_creator/SKILL.md."
            ),
            function=skill_creator_tool.execute,
            parameters={
                "action": {
                    "type": "string",
                    "description": "create | help",
                },
                "skill_name": {
                    "type": "string",
                    "description": "Unique skill name (3-100 chars, slugified to lower/underscore)",
                },
                "display_name": {
                    "type": "string",
                    "description": "Human-readable name (>=5 chars)",
                },
                "description": {
                    "type": "string",
                    "description": "What the skill does (50-300 chars)",
                },
                "skill_type": {
                    "type": "string",
                    "description": "code_generation|analysis|integration|automation|research|design|testing|deployment|debugging|optimization|documentation",
                },
                "domain": {
                    "type": "string",
                    "description": "frontend|backend|devops|data|ai|security|mobile|desktop|general|database|api",
                },
                "complexity": {
                    "type": "string",
                    "description": "beginner|intermediate|advanced",
                },
                "tags": {
                    "type": "array",
                    "description": "List of 1-10 lowercase tags",
                },
                "steps": {
                    "type": "array",
                    "description": "Ordered list of how-to steps (>=1)",
                },
                "validation_criteria": {
                    "type": "array",
                    "description": "List of success/validation criteria (>=1)",
                },
                "prerequisites": {
                    "type": "array",
                    "description": "Optional list of prerequisites",
                    "optional": True,
                },
                "examples": {
                    "type": "array",
                    "description": "Optional list of {input, output} examples",
                    "optional": True,
                },
                "code_template": {
                    "type": "string",
                    "description": "Optional code template body",
                    "optional": True,
                },
                "authorized_tiers": {
                    "type": "array",
                    "description": "Ignored/clamped; skill_creator is always 0xxxx/1xxxx only",
                    "optional": True,
                },
                "agent_id": {
                    "type": "string",
                    "description": "Caller agentium id, used for tier authorization",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        from backend.tools.governance_tool import (
            spawn_agent,
            liquidate_agent,
            create_task,
            dispatch_task,
            complete_task,
            propose_amendment,
            open_vote,
            cast_vote,
            conclude_vote,
            sponsor_amendment,
        )
        # ══════════════════════════════════════════════════════════════════════
        # CODE ANALYZER TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="code_analyze",
            description="Analyze code for syntax errors, lint issues, security vulnerabilities, and complexity metrics. Supports Python (pylint, bandit, mypy) and JS/TS.",
            function=code_analyzer.execute,
            parameters={
                "code":           {"type": "string",  "description": "Source code string to analyze", "optional": True},
                "file_path":      {"type": "string",  "description": "Path to code file (alternative to code)", "optional": True},
                "language":       {"type": "string",  "description": "Language: python, javascript, typescript, json, yaml"},
                "analysis_types": {"type": "array",   "description": "Checks to run: syntax, lint, security, complexity, all", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # WEB SEARCH TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="web_search",
            description=(
                "Search the web for current information. "
                "Use when you need up-to-date news, documentation, facts, or any "
                "information that may be beyond your training knowledge. "
                "Returns ranked results with title, URL, and a text snippet for each. "
                "Results are indexed (0, 1, 2 …) for easy citation. "
                "Provider priority (auto): Tavily → Brave → SerpAPI → DuckDuckGo."
            ),
            function=web_search_tool.execute,
            parameters={
                "query":       {"type": "string",  "description": "Natural language search query"},
                "max_results": {"type": "integer", "description": "Number of results to return, 1–10 (default 5)", "optional": True},
                "provider":    {"type": "string",  "description": "Search provider: auto | tavily | brave | serpapi | duckduckgo (default: auto)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # WEB FETCH TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="web_fetch",
            description=(
                "Fetch a URL and return its content as clean Markdown with a token "
                "budget, so you can read a page without blowing your context window. "
                "Distinct from web_search (which returns result lists). Supports caching "
                "and domain allow-lists. Full reference in "
                "backend/.agentium/skills/web_fetch/SKILL.md."
            ),
            function=web_fetch_tool.execute,
            parameters={
                "action":         {"type": "string",  "description": "fetch | help"},
                "url":            {"type": "string",  "description": "URL to fetch"},
                "max_tokens":     {"type": "integer", "description": "Truncate returned Markdown to ~this token budget (default 4000)", "optional": True},
                "use_cache":      {"type": "boolean", "description": "Serve cached result if <5 min old (default true)", "optional": True},
                "allowed_domains":{"type": "array",   "description": "If set, only these domains are permitted", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # WEB CRAWLER TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="web_crawler",
            description=(
                "Crawl a website depth-first/ breadth-first: fetch a start URL and follow "
                "its links up to a depth and page budget, returning each page as clean "
                "Markdown. Polite by default — honors robots.txt, rate-limits requests, and "
                "blocks private hosts (SSRF guard). Use for multi-page traversal, sitelinks, "
                "and structured site reading. Distinct from web_fetch (single page) and "
                "web_search (result lists). Full reference in "
                "backend/.agentium/skills/web_crawling/SKILL.md."
            ),
            function=web_crawler_tool.execute,
            parameters={
                "action":          {"type": "string",  "description": "crawl | help"},
                "url":             {"type": "string",  "description": "Start URL to crawl (http:// or https://)"},
                "max_depth":       {"type": "integer", "description": "Maximum link-following depth (default 1)", "optional": True},
                "max_pages":       {"type": "integer", "description": "Maximum number of pages to fetch (default 20)", "optional": True},
                "max_tokens":      {"type": "integer", "description": "Truncate each page's Markdown to ~this token budget (default 2000)", "optional": True},
                "stay_on_domain":  {"type": "boolean", "description": "Only follow links within the start domain (default true)", "optional": True},
                "allowed_domains": {"type": "array",   "description": "If set, only these domains are permitted (overrides stay_on_domain)", "optional": True},
                "respect_robots":  {"type": "boolean", "description": "Honor robots.txt Disallow/Allow (default true)", "optional": True},
                "rate_limit_ms":   {"type": "integer", "description": "Delay between requests in ms for politeness (default 200)", "optional": True},
                "use_cache":       {"type": "boolean", "description": "Serve cached page content if available (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # CODE EXECUTION TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="code_execution",
            description=(
                "Execute code in an isolated Docker sandbox (brains vs hands). Raw data "
                "never leaves the sandbox — you receive only a structured summary. Use for "
                "computation, data transforms, or running snippets safely. Distinct from "
                "execute_command (shell). Restricted to 0xxxx/1xxxx/2xxxx. Full reference "
                "in backend/.agentium/skills/code_execution/SKILL.md."
            ),
            function=code_execution_tool.execute,
            parameters={
                "action":         {"type": "string", "description": "execute | help"},
                "code":           {"type": "string", "description": "Source code to run (default language python)"},
                "language":       {"type": "string", "description": "Language (default python)", "optional": True},
                "dependencies":   {"type": "array",  "description": "pip packages to install in the sandbox", "optional": True},
                "input_data":     {"type": "any",    "description": "Input data exposed to code as input_data", "optional": True},
                "timeout_seconds":{"type": "integer","description": "Execution timeout (default 300)", "optional": True},
                "network_access": {"type": "boolean","description": "Allow outbound network in sandbox (default false)", "optional": True},
                "agent_id":       {"type": "string", "description": "Caller agentium id, used for tier authorization", "optional": True},
                "task_id":        {"type": "string", "description": "Optional associated task id", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )
        # Enable strict validation for sensitive code execution
        self.tools["code_execution"]["strict_validation"] = True

        # ══════════════════════════════════════════════════════════════════════
        # TOOL SEARCH TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="tool_search",
            description=(
                "Discover registered tools by describing what you need. Returns ranked "
                "tool names + descriptions scoped to your tier, so you can find the right "
                "tool without being handed the entire tool list. Use 'get' to fetch one "
                "tool's full descriptor. Full reference in "
                "backend/.agentium/skills/tool_search/SKILL.md."
            ),
            function=tool_search_tool.execute,
            parameters={
                "action":  {"type": "string", "description": "search | get | help"},
                "query":   {"type": "string", "description": "Natural-language need / capability phrase (search action)"},
                "name":    {"type": "string", "description": "Tool name to retrieve (get action)", "optional": True},
                "limit":   {"type": "integer","description": "Max results (default 10)", "optional": True},
                "tier":    {"type": "string", "description": "Tier whose tools to search; defaults to caller tier", "optional": True},
                "agent_id":{"type": "string", "description": "Caller agentium id, used for tier authorization", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # DATA TRANSFORM TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="data_transform",
            description="Convert data between formats (JSON/CSV/XML/YAML/Parquet) and perform transformations: filter, sort, aggregate, deduplicate, flatten.",
            function=data_transform_tool.execute,
            parameters={
                "action":        {"type": "string", "description": "convert, filter, aggregate, sort, deduplicate, flatten"},
                "data":          {"type": "string", "description": "Input data (dict, list, or string)", "optional": True},
                "input_format":  {"type": "string", "description": "Input format: json, csv, yaml, xml", "optional": True},
                "output_format": {"type": "string", "description": "Output format: json, csv, yaml, parquet, excel", "optional": True},
                "file_path":     {"type": "string", "description": "Load data from file path instead of data param", "optional": True},
                "query":         {"type": "string", "description": "Filter query e.g. 'age>18,status=active'", "optional": True},
                "options":       {"type": "object", "description": "Extra options: by, descending, group_by, function, separator", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # EMBEDDING TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="embedding",
            description="Generate vector embeddings for text and compute semantic similarity, search, or clustering. Providers: local (sentence-transformers), openai, cohere.",
            function=embedding_tool.execute,
            parameters={
                "action":     {"type": "string",  "description": "embed, similarity, search, cluster"},
                "texts":      {"type": "string",  "description": "String or list of strings to embed", "optional": True},
                "text_a":     {"type": "string",  "description": "First text for similarity comparison", "optional": True},
                "text_b":     {"type": "string",  "description": "Second text for similarity comparison", "optional": True},
                "query":      {"type": "string",  "description": "Query text for semantic search", "optional": True},
                "candidates": {"type": "array",   "description": "Candidate texts to search through", "optional": True},
                "provider":   {"type": "string",  "description": "Embedding provider: local, openai (default: local)", "optional": True},
                "model":      {"type": "string",  "description": "Model name override (optional)", "optional": True},
                "top_k":      {"type": "integer", "description": "Number of results to return for search (default 5)", "optional": True},
                "n_clusters": {"type": "integer", "description": "Number of clusters for cluster action (default 3)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # ETHOS TOOL — agent-callable working memory (read/append/compress/edit)
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="ethos",
            description=(
                "Manage your own working memory (Ethos). Actions: "
                "read (view objective/plan/lessons/progress), "
                "append (add lesson, reasoning artifact, or progress marker), "
                "compress (LLM-driven 75/25 compression of working memory), "
                "edit_identity (propose changes to mission/rules/restrictions — "
                "pending Lead/Head verification), "
                "verify_identity (Lead/Head only — apply a pending identity edit)."
            ),
            function=ethos_tool.execute,
            parameters={
                "action": {
                    "type": "string",
                    "description": "read | append | compress | edit_identity | verify_identity",
                },
                "kind": {
                    "type": "string",
                    "description": "For append: lesson | reasoning | progress",
                    "optional": True,
                },
                "payload": {
                    "type": "any",
                    "description": "For append: dict (lesson/progress) or str/dict (reasoning)",
                    "optional": True,
                },
                "completed_steps": {
                    "type": "array",
                    "description": "For compress: progress-marker keys to drop",
                    "optional": True,
                },
                "patch": {
                    "type": "object",
                    "description": "For edit_identity: {mission_statement|behavioral_rules|restrictions|capabilities: value}",
                    "optional": True,
                },
            },
            authorized_tiers=[
                "0xxxx","1xxxx","2xxxx","3xxxx","4xxxx",
                "5xxxx","6xxxx","7xxxx","8xxxx","9xxxx",
            ],
        )

        # ══════════════════════════════════════════════════════════════════════
        # VECTOR DB TOOL — read/write the shared ChromaDB vector store
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="vector_db",
            description=(
                "Read from and write to the shared ChromaDB vector store that holds "
                "Agentium's collective agent memory (RAG). Use 'query' to semantically "
                "search across knowledge collections, 'get' to fetch a document by id, "
                "and 'add' to store new learnings/patterns (writable collections only — "
                "constitution and constitutional_skills are immutable). 'list_collections' "
                "shows every collection; 'help' explains usage. Full reference and worked "
                "examples are in the skill file at backend/.agentium/skills/vector_db/SKILL.md, "
                "which is indexed into ChromaDB via 'make seed-skills' so you can also find it "
                "by asking 'how do I use the vector DB tool'."
            ),
            function=vector_db_tool.execute,
            parameters={
                "action": {
                    "type": "string",
                    "description": "query | get | add | list_collections | help",
                },
                "query": {
                    "type": "string",
                    "description": "Natural-language search text for action 'query'",
                    "optional": True,
                },
                "collection": {
                    "type": "string",
                    "description": "Single collection key (e.g. task_patterns, council_memory, best_practices)",
                    "optional": True,
                },
                "collection_keys": {
                    "type": "array",
                    "description": "List of collection keys to search (action 'query')",
                    "optional": True,
                },
                "n_results": {
                    "type": "integer",
                    "description": "Max results to return for 'query' (default 5)",
                    "optional": True,
                },
                "filter_dict": {
                    "type": "object",
                    "description": "ChromaDB metadata 'where' filter for 'query' (optional)",
                    "optional": True,
                },
                "doc_id": {
                    "type": "string",
                    "description": "Document id for action 'get'",
                    "optional": True,
                },
                "documents": {
                    "type": "array",
                    "description": "List of document strings to upsert (action 'add')",
                    "optional": True,
                },
                "metadatas": {
                    "type": "array",
                    "description": "List of metadata dicts, one per document (action 'add', optional)",
                    "optional": True,
                },
                "ids": {
                    "type": "array",
                    "description": "List of document ids, one per document (action 'add', optional — auto-generated if omitted)",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # GIT TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="git",
            description="Git version control: clone repos, manage branches, view history/diffs, commit and push changes. Available to every agent tier (0xxxx-6xxxx).",
            function=git_tool.execute,
            parameters={
                "action":    {"type": "string",  "description": "clone, status, log, diff, checkout, pull, commit, push, branch_list, blame"},
                "repo_url":  {"type": "string",  "description": "Repository URL (for clone)", "optional": True},
                "path":      {"type": "string",  "description": "Local repo path", "optional": True},
                "branch":    {"type": "string",  "description": "Branch name", "optional": True},
                "message":   {"type": "string",  "description": "Commit message", "optional": True},
                "files":     {"type": "array",   "description": "Files to stage for commit (omit to stage all)", "optional": True},
                "commit":    {"type": "string",  "description": "Commit hash for diff", "optional": True},
                "file":      {"type": "string",  "description": "File path for blame", "optional": True},
                "limit":     {"type": "integer", "description": "Number of commits for log (default 10)", "optional": True},
                "remote":    {"type": "string",  "description": "Remote name for push (default: origin)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # HTTP API TOOL
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="http_api",
            description="Advanced HTTP client: REST calls with auth (Bearer/Basic/API Key), automatic retries with backoff, rate limit tracking, and response parsing (JSON/XML/HTML).",
            function=http_api_tool.execute,
            parameters={
                "url":              {"type": "string",  "description": "Request URL"},
                "method":           {"type": "string",  "description": "HTTP method: GET, POST, PUT, DELETE, PATCH (default: GET)", "optional": True},
                "headers":          {"type": "object",  "description": "Custom request headers", "optional": True},
                "params":           {"type": "object",  "description": "URL query parameters", "optional": True},
                "data":             {"type": "string",  "description": "Raw request body", "optional": True},
                "json_data":        {"type": "object",  "description": "JSON body (sets Content-Type automatically)", "optional": True},
                "auth_type":        {"type": "string",  "description": "Auth method: bearer, basic, api_key", "optional": True},
                "auth_value":       {"type": "string",  "description": "Auth credential (token, user:pass, or key)", "optional": True},
                "timeout":          {"type": "integer", "description": "Request timeout in seconds (default 30)", "optional": True},
                "retries":          {"type": "integer", "description": "Max retry attempts (default 3)", "optional": True},
                "parse_as":         {"type": "string",  "description": "Response parser: json, xml, html, text, auto (default: json)", "optional": True},
                "follow_redirects": {"type": "boolean", "description": "Follow HTTP redirects (default true)", "optional": True},
                "verify_ssl":       {"type": "boolean", "description": "Verify SSL certificates (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        self.register_tool(
            name="http_api_batch",
            description="Execute multiple HTTP requests concurrently with controlled concurrency.",
            function=http_api_tool.batch_request,
            parameters={
                "requests":    {"type": "array",   "description": "List of request dicts (same params as http_api)"},
                "concurrency": {"type": "integer", "description": "Max concurrent requests (default 5)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # ORIGINAL BUILT-IN TOOLS
        # ══════════════════════════════════════════════════════════════════════

        # ── Browser Tool (original simple navigate/screenshot) ─────────────────
        browser = BrowserTool()  # single instance shared between both
        self.register_tool(
            name="browser_control",
            description="Control web browser for navigation, form filling, and data extraction",
            function=browser.navigate,
            parameters={
                "url": {"type": "string", "description": "URL to navigate to"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="browser_screenshot",
            description="Take screenshot of current browser page",
            function=browser.screenshot,
            parameters={
                "path": {"type": "string", "description": "Save path for screenshot"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        # ── File Tool (original simple read/write) ─────────────────────────────
        file_tool = FileSystemTool()
        self.register_tool(
            name="read_file",
            description=(
                "Read file contents from host filesystem. Whole-file mode returns "
                "raw text (legacy). Precise mode: pass offset (1-based start line) "
                "and/or limit (line count) to read a line range; in precise mode the "
                "returned content is line-numbered and includes total_lines."
            ),
            function=file_tool.read_file,
            parameters={
                "filepath": {"type": "string",  "description": "Absolute file path"},
                "limit":    {"type": "integer", "description": "Max characters to read", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="write_file",
            description="Write content to file on host filesystem",
            function=file_tool.write_file,
            parameters={
                "filepath": {"type": "string", "description": "Absolute file path"},
                "content":  {"type": "string", "description": "Content to write"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="replace_lines",
            description=(
                "Replace an inclusive 1-based line range [start_line, end_line] in a "
                "file with new content. Deterministic (line-addressed) — fails loudly "
                "if start_line/end_line are out of range or start_line > end_line. "
                "Optional .bak backup. Use read_file with offset/limit first to see "
                "line numbers."
            ),
            function=file_tool.replace_lines,
            parameters={
                "filepath":   {"type": "string",  "description": "Absolute file path"},
                "start_line": {"type": "integer", "description": "1-based start line (inclusive)"},
                "end_line":   {"type": "integer", "description": "1-based end line (inclusive)"},
                "content":    {"type": "string",  "description": "Replacement text (may be multi-line)"},
                "backup":     {"type": "boolean", "description": "Write a .bak copy first (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="get_workspace",
            description="Return this agent's host-visible workspace directory where generated files should be written.",
            function=file_tool.get_workspace,
            parameters={
                "agent_id": {"type": "string", "description": "Agentium ID of the calling agent", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ── Shell Tool ─────────────────────────────────────────────────────────
        shell_tool = ShellTool()
        self.register_tool(
            name="execute_command",
            description="Execute shell command on host system",
            function=shell_tool.execute,
            parameters={
                "command": {"type": "array",   "description": "Command and args as list"},
                "timeout": {"type": "integer", "description": "Timeout in seconds", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        # Enable strict validation for sensitive shell execution
        self.tools["execute_command"]["strict_validation"] = True

        # ── Remote Exec Tool ──────────────────────────────────────────────────
        self.register_tool(
            name="remote_exec",
            description=(
                "Run Python code inside an isolated Docker sandbox (Brains vs Hands). "
                "Raw data and PII NEVER leave the sandbox — you receive only a structured "
                "summary: output_schema (column->type), row_count, a sample of at most 3 "
                "truncated rows, stats, and truncated stdout/stderr. Assign your result to "
                "a variable named 'result' (or 'output') to get the best summary. "
                "Use for data processing, file operations inside the sandbox, and (with "
                "network_access=true) opt-in outbound internet via a bridge network. Network "
                "is OFF by default. On opt-in, the intended egress deny-list (private/IMDS/"
                "link-local ranges) is recorded on the container as a label, but is NOT "
                "currently enforced — treat opt-in network as granting outbound internet and "
                "avoid passing secrets. Dangerous patterns (rm -rf /, exec, eval, os.system, "
                "subprocess) are blocked before execution. Full reference in "
                "backend/.agentium/skills/remote_exec/SKILL.md."
            ),
            function=remote_exec_tool_execute,
            parameters={
                "code": {
                    "type": "string",
                    "description": "Python source to execute. Assign output to 'result'/'output'.",
                },
                "input_data": {
                    "type": "any",
                    "description": "Optional input available as 'input_data' in the sandbox (shape/schema only)",
                    "optional": True,
                },
                "dependencies": {
                    "type": "array",
                    "description": "Optional pip packages to install in the sandbox (e.g. ['pandas','numpy'])",
                    "optional": True,
                },
                "network_access": {
                    "type": "boolean",
                    "description": "Allow opt-in outbound internet via bridge network (default False = no network). Deny-list of private/IMDS ranges is recorded as a label but not enforced; avoid secrets.",
                    "optional": True,
                },
                "timeout_seconds": {
                    "type": "integer",
                    "description": "Execution timeout in seconds (default 300, min 10, max 3600)",
                    "optional": True,
                },
                "memory_limit_mb": {
                    "type": "integer",
                    "description": "Memory limit in MB (default 512, min 64, max 8192)",
                    "optional": True,
                },
                "cpu_limit": {
                    "type": "number",
                    "description": "CPU core limit (default 1.0, min 0.1, max 4.0)",
                    "optional": True,
                },
            },
            authorized_tiers=["3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        # Enable strict validation for sensitive remote execution
        self.tools["remote_exec"]["strict_validation"] = True

        # ══════════════════════════════════════════════════════════════════════
        # HOST OS TOOL — cross-platform detection + execution
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="host_detect_os",
            description=(
                "Detect the host system OS outside Docker. Returns full OS profile: "
                "os_family (windows/macos/linux/bsd), distro name, version, "
                "distro_family (debian/rhel/arch/suse/alpine/gentoo/void/nixos/slackware), "
                "architecture, kernel, hostname, package manager, and available operations."
            ),
            function=host_os_tool.detect_os,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="host_list_operations",
            description="List all logical operation names available for cross-platform execution.",
            function=host_os_tool.list_operations,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="host_resolve_command",
            description=(
                "Resolve a logical operation name to the correct OS-native command without executing. "
                "Use to preview what command will run before calling host_execute_for_os."
            ),
            function=host_os_tool.resolve_command,
            parameters={
                "operation":  {"type": "string", "description": "Logical operation name e.g. 'pkg_update'"},
                "os_profile": {"type": "object", "description": "OS profile from host_detect_os (optional)", "optional": True},
                "extra_args": {"type": "array",  "description": "Extra args to append e.g. service name (optional)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="host_execute_for_os",
            description=(
                "Detect host OS and execute the correct command for a logical operation automatically. "
                "Operations: pkg_update, pkg_upgrade, os_version, cpu_info, memory_info, disk_info, "
                "uptime, hostname, network_interfaces, open_ports, ping, dns_lookup, list_processes, "
                "kill_process, list_services, service_start, service_stop, list_users, whoami, "
                "env_vars, installed_packages, kernel_version, architecture."
            ),
            function=host_os_tool.execute_for_os,
            parameters={
                "operation":         {"type": "string",  "description": "Logical operation name"},
                "extra_args":        {"type": "array",   "description": "Extra args e.g. ['nginx'] for service_start", "optional": True},
                "timeout":           {"type": "integer", "description": "Timeout in seconds (default 120)", "optional": True},
                "working_directory": {"type": "string",  "description": "Working directory (optional)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="host_smart_execute",
            description=(
                "Execute a raw command on host with safety checks. "
                "Use host_execute_for_os with a logical operation name when possible."
            ),
            function=host_os_tool.smart_execute,
            parameters={
                "raw_command":       {"type": "array",   "description": "Command and args as list"},
                "timeout":           {"type": "integer", "description": "Timeout in seconds (default 120)", "optional": True},
                "working_directory": {"type": "string",  "description": "Working directory (optional)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        # Enable strict validation for sensitive smart execution
        self.tools["host_smart_execute"]["strict_validation"] = True

        # ══════════════════════════════════════════════════════════════════════
        # DESKTOP TOOL — mouse, keyboard, files, documents, browser
        # ══════════════════════════════════════════════════════════════════════

        # ── Mouse & Keyboard ───────────────────────────────────────────────────
        self.register_tool(
            name="desktop_mouse_move",
            description="Move mouse cursor to absolute screen coordinates (x, y).",
            function=mouse_kb_tool.move,
            parameters={
                "x":        {"type": "integer", "description": "X coordinate"},
                "y":        {"type": "integer", "description": "Y coordinate"},
                "duration": {"type": "number",  "description": "Movement duration in seconds (default 0.2)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_click",
            description="Click mouse at coordinates. button: left | right | middle.",
            function=mouse_kb_tool.click,
            parameters={
                "x":      {"type": "integer", "description": "X coordinate"},
                "y":      {"type": "integer", "description": "Y coordinate"},
                "button": {"type": "string",  "description": "left | right | middle (default left)", "optional": True},
                "clicks": {"type": "integer", "description": "Number of clicks (default 1)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_double_click",
            description="Double-click at screen coordinates.",
            function=mouse_kb_tool.double_click,
            parameters={
                "x": {"type": "integer", "description": "X coordinate"},
                "y": {"type": "integer", "description": "Y coordinate"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_right_click",
            description="Right-click at screen coordinates.",
            function=mouse_kb_tool.right_click,
            parameters={
                "x": {"type": "integer", "description": "X coordinate"},
                "y": {"type": "integer", "description": "Y coordinate"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_drag",
            description="Click and drag from one position to another.",
            function=mouse_kb_tool.drag,
            parameters={
                "from_x":   {"type": "integer", "description": "Start X"},
                "from_y":   {"type": "integer", "description": "Start Y"},
                "to_x":     {"type": "integer", "description": "End X"},
                "to_y":     {"type": "integer", "description": "End Y"},
                "duration": {"type": "number",  "description": "Drag duration in seconds (default 0.5)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_scroll",
            description="Scroll at screen position. direction: up | down | left | right.",
            function=mouse_kb_tool.scroll,
            parameters={
                "x":         {"type": "integer", "description": "X coordinate"},
                "y":         {"type": "integer", "description": "Y coordinate"},
                "clicks":    {"type": "integer", "description": "Scroll steps (default 3)", "optional": True},
                "direction": {"type": "string",  "description": "up | down | left | right", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_mouse_position",
            description="Get current mouse cursor (x, y) position.",
            function=mouse_kb_tool.get_position,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_keyboard_type",
            description="Type a string of text at the current cursor position.",
            function=mouse_kb_tool.type_text,
            parameters={
                "text":     {"type": "string", "description": "Text to type"},
                "interval": {"type": "number", "description": "Delay between keystrokes in seconds (default 0.02)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_keyboard_press",
            description=(
                "Press a single key. Supported keys: enter, tab, backspace, delete, escape, "
                "space, up, down, left, right, home, end, pageup, pagedown, f1-f12, "
                "ctrl, alt, shift, win, cmd, and all letter/number keys."
            ),
            function=mouse_kb_tool.press_key,
            parameters={
                "key": {"type": "string", "description": "Key name e.g. 'enter', 'escape', 'f5'"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_keyboard_hotkey",
            description=(
                "Press a key combination simultaneously. "
                "Examples: ['ctrl','c'], ['ctrl','alt','delete'], ['cmd','space']"
            ),
            function=mouse_kb_tool.hotkey,
            parameters={
                "keys": {"type": "array", "description": "List of key names to press together"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_keyboard_key_down",
            description="Hold a key down. Use desktop_keyboard_key_up to release.",
            function=mouse_kb_tool.key_down,
            parameters={
                "key": {"type": "string", "description": "Key name to hold"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_keyboard_key_up",
            description="Release a held key.",
            function=mouse_kb_tool.key_up,
            parameters={
                "key": {"type": "string", "description": "Key name to release"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_screenshot",
            description="Take a screenshot of the entire desktop and save to a file.",
            function=mouse_kb_tool.screenshot,
            parameters={
                "save_path": {"type": "string", "description": "File path to save screenshot (default /tmp/desktop_screenshot.png)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_screen_size",
            description="Get the host screen resolution (width x height).",
            function=mouse_kb_tool.get_screen_size,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_find_on_screen",
            description=(
                "Find a reference image on screen and return its centre coordinates. "
                "Requires opencv-python for confidence-based matching."
            ),
            function=mouse_kb_tool.find_on_screen,
            parameters={
                "image_path": {"type": "string", "description": "Path to reference image (PNG/JPG)"},
                "confidence": {"type": "number", "description": "Match threshold 0.0-1.0 (default 0.9)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ── File Management ────────────────────────────────────────────────────
        self.register_tool(
            name="desktop_open_file",
            description="Open a file with the OS default application (GUI).",
            function=desktop_file_tool.open_file,
            parameters={
                "filepath": {"type": "string", "description": "Absolute path to file"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_create_file",
            description="Create a new file with optional initial content.",
            function=desktop_file_tool.create_file,
            parameters={
                "filepath": {"type": "string", "description": "Path for new file. Use /host_home/... for the host user's home (e.g. /host_home/Desktop/file.txt) or /host/... for the host root. These mounts are writable."},
                "content":  {"type": "string", "description": "Initial file content (optional)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_read_file",
            description="Read file contents with optional line offset and limit.",
            function=desktop_file_tool.read_file,
            parameters={
                "filepath": {"type": "string",  "description": "Path to file. Use /host_home/... (host home) or /host/... (host root); both are writable mounts."},
                "offset":   {"type": "integer", "description": "Line offset to start reading from (default 0)", "optional": True},
                "limit":    {"type": "integer", "description": "Max lines to return (default 500)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_save_file",
            description="Write content to a file, with optional .bak backup.",
            function=desktop_file_tool.save_file,
            parameters={
                "filepath": {"type": "string",  "description": "Path to file. Use /host_home/... (host home) or /host/... (host root); both are writable mounts."},
                "content":  {"type": "string",  "description": "Content to write"},
                "backup":   {"type": "boolean", "description": "Create .bak backup before overwriting (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_delete_file",
            description="Delete a file or directory. confirm must be true to proceed.",
            function=desktop_file_tool.delete_file,
            parameters={
                "filepath": {"type": "string",  "description": "Path to file or directory. Use /host_home/... (host home) or /host/... (host root)."},
                "confirm":  {"type": "boolean", "description": "Must be true to confirm deletion"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        # Enable strict validation for sensitive file deletion
        self.tools["desktop_delete_file"]["strict_validation"] = True

        self.register_tool(
            name="desktop_copy_file",
            description="Copy a file or directory from src to dst.",
            function=desktop_file_tool.copy_file,
            parameters={
                "src": {"type": "string", "description": "Source path. Use /host_home/... or /host/... (writable host mounts)."},
                "dst": {"type": "string", "description": "Destination path. Use /host_home/... or /host/... (writable host mounts)."},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_move_file",
            description="Move or rename a file or directory.",
            function=desktop_file_tool.move_file,
            parameters={
                "src": {"type": "string", "description": "Source path. Use /host_home/... or /host/... (writable host mounts)."},
                "dst": {"type": "string", "description": "Destination path. Use /host_home/... or /host/... (writable host mounts)."},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_list_directory",
            description="List directory contents with name, size, type, and modified date.",
            function=desktop_file_tool.list_directory,
            parameters={
                "path":        {"type": "string",  "description": "Directory path. Use /host_home/... (host home) or /host/... (host root); both are writable mounts."},
                "show_hidden": {"type": "boolean", "description": "Include hidden files (default false)", "optional": True},
                "recursive":   {"type": "boolean", "description": "List recursively (default false)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ── Document Editing ───────────────────────────────────────────────────
        self.register_tool(
            name="desktop_read_document",
            description=(
                "Read a document and return structured content. "
                "Supports: .txt .md .json .csv .docx .xlsx and common code/config files."
            ),
            function=desktop_doc_tool.read_document,
            parameters={
                "filepath": {"type": "string", "description": "Path to document. Use /host_home/... (host home, e.g. /host_home/Desktop/x.md) or /host/... (host root)."},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_create_document",
            description="Create a new document. doc_type: txt | md | docx | xlsx | json | csv",
            function=desktop_doc_tool.create_document,
            parameters={
                "filepath": {"type": "string", "description": "Path for new document. Use /host_home/... (host home, e.g. /host_home/Desktop/x.md) or /host/... (host root). Both are writable."},
                "content":  {"type": "string", "description": "Initial content (optional, plain text types only)", "optional": True},
                "doc_type": {"type": "string", "description": "txt | md | docx | xlsx | json | csv", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_edit_document",
            description=(
                "Apply structured edits to a document. "
                "For .txt/.md: replace, append, prepend, insert_line, delete_line. "
                "For .docx: append_paragraph, add_heading, add_table, replace. "
                "For .xlsx: set_cell, append_row, add_sheet. "
                "Always creates a .bak backup before editing."
            ),
            function=desktop_doc_tool.edit_document,
            parameters={
                "filepath": {"type": "string", "description": "Path to document. Use /host_home/... (host home) or /host/... (host root)."},
                "edits":    {"type": "array",  "description": "List of edit operation dicts"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_save_document",
            description=(
                "Save content to a document. "
                "For .json pass a dict, for .csv pass a list of dicts, for others pass a string."
            ),
            function=desktop_doc_tool.save_document,
            parameters={
                "filepath": {"type": "string",  "description": "Path to document. Use /host_home/... (host home) or /host/... (host root)."},
                "content":  {"type": "string",  "description": "Content: string | dict | list"},
                "backup":   {"type": "boolean", "description": "Create .bak backup (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ── Browser Automation (Playwright, full-featured) ─────────────────────
        self.register_tool(
            name="desktop_browser_navigate",
            description="Navigate to a URL in the automated browser.",
            function=desktop_browser_tool.browse_to,
            parameters={
                "url":        {"type": "string",  "description": "URL to navigate to"},
                "wait_until": {"type": "string",  "description": "domcontentloaded | load | networkidle (default domcontentloaded)", "optional": True},
                "headless":   {"type": "boolean", "description": "Run browser headless (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_get_text",
            description="Extract visible text from a CSS selector on the current page (default: full body).",
            function=desktop_browser_tool.browser_get_text,
            parameters={
                "selector": {"type": "string",  "description": "CSS selector (default 'body')", "optional": True},
                "limit":    {"type": "integer", "description": "Max characters to return (default 5000)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_click",
            description="Click an element on the current page by CSS selector.",
            function=desktop_browser_tool.browser_click,
            parameters={
                "selector": {"type": "string", "description": "CSS selector of element to click"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_type",
            description="Type text into an input field by CSS selector.",
            function=desktop_browser_tool.browser_type,
            parameters={
                "selector":    {"type": "string",  "description": "CSS selector of input field"},
                "text":        {"type": "string",  "description": "Text to type"},
                "clear_first": {"type": "boolean", "description": "Clear field before typing (default true)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_fill_form",
            description=(
                "Fill multiple form fields at once and optionally submit. "
                "fields: {css_selector: value_to_fill}"
            ),
            function=desktop_browser_tool.browser_fill_form,
            parameters={
                "fields":          {"type": "object", "description": "Dict of {css_selector: value}"},
                "submit_selector": {"type": "string", "description": "CSS selector of submit button (optional)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_screenshot",
            description="Take a screenshot of the current browser page.",
            function=desktop_browser_tool.browser_screenshot,
            parameters={
                "save_path": {"type": "string",  "description": "File path to save screenshot", "optional": True},
                "full_page": {"type": "boolean", "description": "Capture full scrollable page (default false)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_scroll",
            description="Scroll the browser page. direction: up | down | top | bottom.",
            function=desktop_browser_tool.browser_scroll,
            parameters={
                "direction": {"type": "string",  "description": "up | down | top | bottom"},
                "amount":    {"type": "integer", "description": "Pixels to scroll (default 500)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_back",
            description="Navigate the browser back to the previous page.",
            function=desktop_browser_tool.browser_back,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_forward",
            description="Navigate the browser forward.",
            function=desktop_browser_tool.browser_forward,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_find_element",
            description="Check if an element exists on the page and return its properties.",
            function=desktop_browser_tool.browser_find_element,
            parameters={
                "selector": {"type": "string", "description": "CSS selector to find"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_execute_js",
            description="Execute JavaScript in the browser page and return the result.",
            function=desktop_browser_tool.browser_execute_js,
            parameters={
                "script": {"type": "string", "description": "JavaScript code to execute"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_get_links",
            description="Extract all hyperlinks from the current page.",
            function=desktop_browser_tool.browser_get_links,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_download",
            description="Download a file from a URL via the browser.",
            function=desktop_browser_tool.browser_download,
            parameters={
                "url":       {"type": "string", "description": "URL of file to download"},
                "save_path": {"type": "string", "description": "Local path to save the file"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_current_url",
            description="Return the current URL of the open browser page.",
            function=desktop_browser_tool.get_current_url,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="desktop_browser_close",
            description="Close the browser and free all resources.",
            function=desktop_browser_tool.browser_close,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # USER PREFERENCE TOOL
        # ══════════════════════════════════════════════════════════════════════
        from backend.tools.user_preference_tool import user_preference_tool

        self.register_tool(
            name="preference_get",
            description="Get a user preference value. Returns value and editability status.",
            function=user_preference_tool.get_preference,
            parameters={
                "key":        {"type": "string", "description": "Preference key (e.g., 'ui.theme', 'agents.timeout')"},
                "agent_tier": {"type": "string", "description": "Agent tier (0xxxx, 1xxxx, 2xxxx, 3xxxx)"},
                "agent_id":   {"type": "string", "description": "Agentium ID of the calling agent"},
                "user_id":    {"type": "string", "description": "User ID (optional, for user-specific prefs)", "optional": True},
                "default":    {"type": "string", "description": "Default value if preference not found", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="preference_set",
            description="Set a user preference value. Requires appropriate agent tier permissions.",
            function=user_preference_tool.set_preference,
            parameters={
                "key":        {"type": "string", "description": "Preference key to set"},
                "value":      {"type": "string", "description": "New value (any JSON-serializable type)"},
                "agent_tier": {"type": "string", "description": "Agent tier (0xxxx, 1xxxx, 2xxxx)"},
                "agent_id":   {"type": "string", "description": "Agentium ID of the calling agent"},
                "user_id":    {"type": "string", "description": "User ID (optional)", "optional": True},
                "reason":     {"type": "string", "description": "Reason for the change", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )
        self.register_tool(
            name="preference_list",
            description="List all preferences accessible to this agent tier.",
            function=user_preference_tool.list_preferences,
            parameters={
                "agent_tier":     {"type": "string",  "description": "Agent tier (0xxxx, 1xxxx, 2xxxx, 3xxxx)"},
                "agent_id":       {"type": "string",  "description": "Agentium ID of the calling agent"},
                "user_id":        {"type": "string",  "description": "User ID (optional)", "optional": True},
                "category":       {"type": "string",  "description": "Filter by category", "optional": True},
                "include_values": {"type": "boolean", "description": "Include values in response", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="preference_categories",
            description="Get list of preference categories accessible to this agent tier.",
            function=user_preference_tool.get_categories,
            parameters={
                "agent_tier": {"type": "string", "description": "Agent tier (0xxxx, 1xxxx, 2xxxx, 3xxxx)"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="preference_bulk_update",
            description="Update multiple preferences at once. Each update is validated individually.",
            function=user_preference_tool.bulk_update,
            parameters={
                "preferences": {"type": "object", "description": "Map of keys to values {key: value}"},
                "agent_tier":  {"type": "string", "description": "Agent tier (0xxxx, 1xxxx, 2xxxx)"},
                "agent_id":    {"type": "string", "description": "Agentium ID of the calling agent"},
                "user_id":     {"type": "string", "description": "User ID (optional)", "optional": True},
                "reason":      {"type": "string", "description": "Reason for bulk update", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # NODRIVER TOOL — stealth/undetected browser automation
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="nodriver_navigate",
            description=(
                "Navigate the stealth browser to a URL. "
                "Bypasses most WAF / anti-bot protections (Cloudflare, DataDome, etc.). "
                "Returns the page title and resolved URL. "
                "Use new_tab=True to open a parallel session."
            ),
            function=nodriver_tool.navigate,
            parameters={
                "url":        {"type": "string",  "description": "Destination URL (include https://)"},
                "new_tab":    {"type": "boolean", "description": "Open in a new tab (default false)", "optional": True},
                "new_window": {"type": "boolean", "description": "Open in a new window (default false)", "optional": True},
                "timeout":    {"type": "number",  "description": "Page-load timeout in seconds (default 30)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_get_content",
            description="Return the HTML content of the current stealth browser page.",
            function=nodriver_tool.get_content,
            parameters={
                "max_chars": {"type": "integer", "description": "Max characters to return (default 8000)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_find_element",
            description=(
                "Find a page element by visible text using nodriver's smart shortest-match algorithm. "
                "Retries until timeout. Great for cookie banners, buttons, labels."
            ),
            function=nodriver_tool.find_element,
            parameters={
                "text":       {"type": "string",  "description": "Visible text to search for"},
                "best_match": {"type": "boolean", "description": "Return shortest/closest match (default true)", "optional": True},
                "timeout":    {"type": "number",  "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_find_all_elements",
            description="Find all elements containing the given visible text.",
            function=nodriver_tool.find_all_elements,
            parameters={
                "text":    {"type": "string", "description": "Visible text to search for"},
                "timeout": {"type": "number", "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_select",
            description=(
                "Select a single element by CSS selector (waits until it appears). "
                "Also works inside iframes. "
                "Example selectors: 'input[type=email]', '[role=button]', 'a[href] > div > img'."
            ),
            function=nodriver_tool.select_element,
            parameters={
                "css_selector": {"type": "string", "description": "CSS selector string"},
                "timeout":      {"type": "number", "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_select_all",
            description="Select all elements matching a CSS selector (including inside iframes).",
            function=nodriver_tool.select_all_elements,
            parameters={
                "css_selector": {"type": "string", "description": "CSS selector string"},
                "timeout":      {"type": "number", "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_xpath",
            description="Find a page node using an XPath selector.",
            function=nodriver_tool.xpath,
            parameters={
                "xpath_selector": {"type": "string", "description": "XPath expression"},
                "timeout":        {"type": "number", "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_click",
            description=(
                "Click a page element located by CSS selector OR visible text. "
                "Supply exactly one of 'selector' or 'text'."
            ),
            function=nodriver_tool.click_element,
            parameters={
                "selector":   {"type": "string",  "description": "CSS selector (optional if text given)", "optional": True},
                "text":       {"type": "string",  "description": "Visible text (optional if selector given)", "optional": True},
                "best_match": {"type": "boolean", "description": "Use best-match text algorithm (default true)", "optional": True},
                "timeout":    {"type": "number",  "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_send_keys",
            description="Type text or option values into the element matched by a CSS selector.",
            function=nodriver_tool.send_keys,
            parameters={
                "selector": {"type": "string", "description": "CSS selector for the target element"},
                "keys":     {"type": "string", "description": "Text / keys to send"},
                "timeout":  {"type": "number", "description": "Retry timeout in seconds (default 10)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_evaluate",
            description=(
                "Execute arbitrary JavaScript in the current page context and return the result. "
                "Example: {\"expression\": \"document.querySelectorAll('a').length\"}"
            ),
            function=nodriver_tool.evaluate,
            parameters={
                "expression": {"type": "string", "description": "JavaScript expression to evaluate"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_scroll",
            description="Scroll the current page up or down by a pixel amount.",
            function=nodriver_tool.scroll,
            parameters={
                "amount":    {"type": "integer", "description": "Pixels to scroll (default 200)", "optional": True},
                "direction": {"type": "string",  "description": "'down' or 'up' (default 'down')", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_screenshot",
            description="Save a screenshot of the current stealth browser page to a file.",
            function=nodriver_tool.screenshot,
            parameters={
                "save_path": {"type": "string", "description": "File path to save PNG (default /tmp/nodriver_screenshot.png)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_save_cookies",
            description="Save current session cookies to a JSON file for reuse across runs.",
            function=nodriver_tool.save_cookies,
            parameters={
                "filepath": {"type": "string", "description": "Destination file path for cookies JSON"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_load_cookies",
            description="Restore session cookies from a JSON file (previously saved by nodriver_save_cookies).",
            function=nodriver_tool.load_cookies,
            parameters={
                "filepath": {"type": "string", "description": "Source file path for cookies JSON"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_get_local_storage",
            description="Read the current page's localStorage and return it as a dict.",
            function=nodriver_tool.get_local_storage,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_set_local_storage",
            description="Write key-value pairs into the current page's localStorage.",
            function=nodriver_tool.set_local_storage,
            parameters={
                "data": {"type": "object", "description": "Dict of key-value pairs to set"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_cf_verify",
            description=(
                "Automatically click the Cloudflare 'I am human' checkbox. "
                "Requires opencv-python. Only works in non-expert mode."
            ),
            function=nodriver_tool.cf_verify,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_bypass_insecure_warning",
            description="Click through the browser's 'your connection is not private' warning (e.g. for self-signed certs).",
            function=nodriver_tool.bypass_insecure_warning,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="nodriver_reload",
            description="Reload the current stealth browser page.",
            function=nodriver_tool.reload,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_close_tab",
            description="Close the currently active stealth browser tab.",
            function=nodriver_tool.close_tab,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="nodriver_close",
            description="Shut down the stealth browser entirely and free all resources.",
            function=nodriver_tool.close,
            parameters={},
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # DEEP THINK TOOL — universal extended reasoning, all providers
        # ══════════════════════════════════════════════════════════════════════
        # Routes to Anthropic native extended thinking when an active Anthropic
        # config is present; falls back to a structured XML chain-of-thought
        # prompt on any other provider (OpenAI, Groq, Gemini, local, etc.).
        # The tool executor (tool_creation_service.execute_tool) automatically
        # injects 'db' and 'agent_id' because deep_think_tool.execute declares
        # them in its signature — all other tools are unaffected.
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="deep_think",
            description=(
                "Perform deep structured reasoning before answering. "
                "Use for complex planning, debugging, multi-step logic, "
                "trade-off analysis, architecture decisions, or any task "
                "where thinking carefully before answering improves quality. "
                "Automatically uses Anthropic extended thinking if an active "
                "Anthropic config is available; otherwise uses structured "
                "chain-of-thought on any configured provider. "
                "Returns: thinking_text (full reasoning scratchpad), "
                "conclusion (final answer), confidence (0.0–1.0), "
                "and provider_path so callers know which path ran."
            ),
            function=deep_think_tool.execute,
            parameters={
                "problem": {
                    "type":        "string",
                    "description": "The question, task, or problem to reason through deeply.",
                },
                "context": {
                    "type":        "string",
                    "description": "Optional background context or constraints.",
                    "optional":    True,
                },
                "budget_tokens": {
                    "type":        "integer",
                    "description": "Thinking token budget 1024–32000 (Anthropic path only, default 8000).",
                    "optional":    True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # TEXT EDITOR TOOL — view, create, str_replace, insert, undo
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="text_editor",
            description=(
                "Persistent text-file editor with undo history. "
                "Actions: view (read file or line range), create (write new file), "
                "str_replace (replace a unique string — fails if 0 or >1 occurrences), "
                "insert (insert text before a 1-based line number), "
                "undo_edit (revert the last change to a file)."
            ),
            function=text_editor_tool.execute,
            parameters={
                "action":      {"type": "string",  "description": "view | create | str_replace | insert | undo_edit"},
                "path":        {"type": "string",  "description": "Absolute path to the target file"},
                "content":     {"type": "string",  "description": "Full file content — required for 'create'", "optional": True},
                "old_str":     {"type": "string",  "description": "Exact unique string to find — required for 'str_replace'", "optional": True},
                "new_str":     {"type": "string",  "description": "Replacement text — required for 'str_replace' (use '' to delete)", "optional": True},
                "insert_line": {"type": "integer", "description": "1-based line number to insert before — required for 'insert'", "optional": True},
                "insert_text": {"type": "string",  "description": "Text to insert — required for 'insert'", "optional": True},
                "view_range":  {"type": "array",   "description": "[start_line, end_line] for partial view — optional for 'view'", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )

        # ═══════════════════════════════════════════════════════════
        # GOVERNANCE TOOLS
        # ═══════════════════════════════════════════════════════════
        self.register_tool(
            name="spawn_agent",
            description=(
                "Spawn a new agent under your authority. agent_type must be "
                "'council' (Head only), 'lead', or 'task'. Returns the new agent id."
            ),
            function=spawn_agent,
            parameters={
                "agent_type": {"type": "string", "description": "council | lead | task"},
                "name": {"type": "string", "description": "Name for the new agent"},
                "description": {"type": "string", "description": "Role/purpose description"},
                "capabilities": {"type": "array", "description": "Optional custom capabilities (task only)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )
        self.register_tool(
            name="liquidate_agent",
            description="Retire/terminate an agent. Cannot liquidate the Head (00001).",
            function=liquidate_agent,
            parameters={
                "target_agentium_id": {"type": "string", "description": "Agentium ID of the agent to liquidate"},
                "reason": {"type": "string", "description": "Justification for liquidation"},
            },
            authorized_tiers=["0xxxx", "2xxxx"],
        )
        self.register_tool(
            name="create_task",
            description="Create a new task under your authority. Opens Council deliberation if a Council exists.",
            function=create_task,
            parameters={
                "title": {"type": "string", "description": "Short task title"},
                "description": {"type": "string", "description": "Task description"},
                "priority": {"type": "string", "description": "low | normal | high | critical", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )
        self.register_tool(
            name="dispatch_task",
            description="Assign a task to a Lead (or auto-pick an available Lead). Triggers critic review.",
            function=dispatch_task,
            parameters={
                "task_id": {"type": "string", "description": "Agentium ID of the task"},
                "target_agentium_id": {"type": "string", "description": "Lead agent ID (optional; auto-picks if omitted)", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx"],
        )
        self.register_tool(
            name="complete_task",
            description="Mark a task as completed with a result summary.",
            function=complete_task,
            parameters={
                "task_id": {"type": "string", "description": "Agentium ID of the task"},
                "result_summary": {"type": "string", "description": "Summary of the completed work"},
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx", "7xxxx", "8xxxx", "9xxxx"],
        )
        self.register_tool(
            name="propose_amendment",
            description="Propose a constitutional amendment. Returns the new amendment id.",
            function=propose_amendment,
            parameters={
                "title": {"type": "string", "description": "Amendment title"},
                "description": {"type": "string", "description": "Rationale for the amendment"},
                "proposed_text": {"type": "string", "description": "The proposed change (markdown diff)"},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="open_vote",
            description="Open voting on a proposed amendment.",
            function=open_vote,
            parameters={"amendment_id": {"type": "string", "description": "Amendment ID"}},
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="cast_vote",
            description="Cast your vote on an open amendment. vote: for | against | abstain.",
            function=cast_vote,
            parameters={
                "amendment_id": {"type": "string", "description": "Amendment ID"},
                "vote": {"type": "string", "description": "for | against | abstain"},
                "rationale": {"type": "string", "description": "Optional reasoning", "optional": True},
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )
        self.register_tool(
            name="conclude_vote",
            description="Conclude voting and ratify/rollback the amendment (Head only).",
            function=conclude_vote,
            parameters={"amendment_id": {"type": "string", "description": "Amendment ID"}},
            authorized_tiers=["0xxxx"],
        )
        self.register_tool(
            name="sponsor_amendment",
            description="Sponsor a proposed amendment. Requires 2 sponsors (Council/Head) to enter deliberation.",
            function=sponsor_amendment,
            parameters={"amendment_id": {"type": "string", "description": "Amendment ID"}},
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # AGENT-CALLABLE MCP SERVER REGISTRATION
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="add_mcp_server",
            description=(
                "Propose and register a new MCP server. Connects to the server, "
                "auto-discovers its available tools (capabilities), and opens a "
                "Council vote. Head agents auto-approve immediately; Council agents "
                "queue the proposal for a vote. Tier must be pre_approved, "
                "restricted, or forbidden."
            ),
            function=add_mcp_server,
            parameters={
                "name": {"type": "string", "description": "Unique MCP server name"},
                "description": {"type": "string", "description": "Human-readable description"},
                "server_url": {
                    "type": "string",
                    "description": "MCP server connection string / stdio command",
                },
                "tier": {
                    "type": "string",
                    "description": "Constitutional tier: pre_approved | restricted | forbidden",
                    "enum": ["pre_approved", "restricted", "forbidden"],
                },
                "constitutional_article": {
                    "type": "string",
                    "description": "Optional Constitution article governing this tool",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        self.register_tool(
            name="vote_on_mcp_server",
            description=(
                "Cast a Council vote (for | against | abstain) on a pending MCP "
                "server proposal created via add_mcp_server. On quorum approval the "
                "server is registered live as mcp__<name>."
            ),
            function=vote_on_mcp_server,
            parameters={
                "tool_id": {"type": "string", "description": "MCPTool id from add_mcp_server"},
                "vote": {
                    "type": "string",
                    "description": "for | against | abstain",
                    "enum": ["for", "against", "abstain"],
                },
            },
            authorized_tiers=["0xxxx", "1xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # CHAT CONTEXT RECOVERY (Task 2.1) — on-demand full-history retrieval
        # ══════════════════════════════════════════════════════════════════════
        from backend.services.chat_context import get_full_history, search_chat_history

        self.register_tool(
            name="get_full_history",
            description=(
                "Retrieve the full, chronological Sovereign↔Head chat history "
                "(deduplicated) when the recent context window is insufficient to "
                "answer. Use this to recover facts, decisions, or instructions from "
                "earlier in the conversation that were summarized or scrolled out of "
                "the sliding window. Returns role/content turns oldest-first."
            ),
            function=get_full_history,
            parameters={
                "limit": {
                    "type": "integer",
                    "description": "Max turns to return (default 50, max 200)",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx"],
        )

        self.register_tool(
            name="search_chat_history",
            description=(
                "Search past Sovereign↔Head chat turns containing a query string "
                "when you need a specific earlier fact, decision, or instruction that "
                "may have been summarized or scrolled out of the sliding window."
            ),
            function=search_chat_history,
            parameters={
                "query": {"type": "string", "description": "Substring to search for"},
                "limit": {
                    "type": "integer",
                    "description": "Max matching turns to return (default 20)",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx"],
        )

        # ══════════════════════════════════════════════════════════
        # USER CLARIFICATION — agent asks the Sovereign a question
        # ══════════════════════════════════════════════════════════
        self.register_tool(
            name="request_user_clarification",
            description=(
                "Ask the Sovereign (the user) a structured clarifying question during "
                "a chat turn — e.g. choose an option or type a free-text answer. Use "
                "when you need the user's input or decision before proceeding. Posts an "
                "interactive card to the chat; the user's answer is recorded and appears "
                "in later chat history. Fire-and-forget: continue your turn after posting."
            ),
            function=_clarification_tool,
            parameters={
                "title": {
                    "type": "string",
                    "description": "Optional heading for the question card",
                    "optional": True,
                },
                "questions": {
                    "type": "array",
                    "description": (
                        "List of questions. Each item: "
                        "{id: str, question: str, "
                        "input_type: 'single_select'|'multi_select', required: bool, "
                        "options: [{id: str, label: str, value: str}]}. "
                        "Keep ids unique and stable across questions."
                    ),
                },
                "expires_at": {
                    "type": "string",
                    "description": "ISO-8601 expiry (optional; defaults to 10 minutes)",
                    "optional": True,
                },
            },
            authorized_tiers=[
                "0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx",
            ],
        )

        # ══════════════════════════════════════════════════════════════════════
        # DECIDE TOOL — routing SIGNAL only (no-op; not real work)
        # The Head's chat path injects this tool so the model can classify its
        # action (reply/create_task/...) in the same turn as its reply. The
        # decision is read from the generated message's tool_calls; the tool
        # itself never executes real work. Restricted to 0xxxx (Head) tier.
        # ══════════════════════════════════════════════════════════════════════
        async def _decide_tool(
            action=None,
            rationale=None,
            target_tier=None,
            task_brief=None,
            tools_considered=None,
            confidence=None,
            media_intent=None,
            media_brief=None,
        ):
            return {"status": "ok", "recorded": True}

        self.register_tool(
            name="decide",
            description="Decide what action this agent should take for the user message.",
            function=_decide_tool,
            parameters={
                "action": {
                    "type": "string",
                    "enum": [
                        "reply", "create_task", "spawn_agent",
                        "dispatch_task", "vote", "delegate",
                    ],
                },
                "rationale": {"type": "string"},
                "target_tier": {"type": "string"},
                "task_brief": {"type": "string"},
                "tools_considered": {
                    "type": "array", "items": {"type": "string"},
                },
                "confidence": {"type": "number"},
                "media_intent": {
                    "type": "string",
                    "enum": ["none", "video", "audio", "both"],
                    "description": (
                        "Media creation intent. Use 'video', 'audio', or 'both' only "
                        "when the user asks to create/generate video or audio (including "
                        "from uploaded attachments). Use 'none' for analysis, editing, "
                        "transcription, or unrelated requests."
                    ),
                    "optional": True,
                },
                "media_brief": {
                    "type": "string",
                    "description": (
                        "Short description of the requested media creation when "
                        "media_intent is not 'none'."
                    ),
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx"],
        )

        # ══════════════════════════════════════════════════════════════════════
        # TASK MANAGEMENT TOOL — first-class programmatic task CRUD for agents
        # (spec §3.7). Lead+ agents may create/close/edit; Task agents may only
        # update the status of tasks assigned to them. Tier policy is enforced
        # inside the tool (see backend/tools/task_management_tool.py).
        # ══════════════════════════════════════════════════════════════════════
        self.register_tool(
            name="task_management",
            description=(
                "First-class task management for agents. Actions: "
                "create, get, update, list, close. Lead+ agents (0xxxx/1xxxx/2xxxx) "
                "may create and close tasks and edit any field; Task agents "
                "(3xxxx-6xxxx) may only update the status of tasks assigned to them. "
                "On create/close the caller is recorded as created_by/actor; status "
                "changes are validated by the task state machine. Full reference in "
                "backend/.agentium/skills/task_management/SKILL.md."
            ),
            function=task_management_tool.execute,
            parameters={
                "action": {
                    "type": "string",
                    "description": "create | get | update | list | close | help",
                },
                "task_id": {
                    "type": "string",
                    "description": "Task id or agentium_id (for get/update/close)",
                    "optional": True,
                },
                "title": {
                    "type": "string",
                    "description": "Task title (create; optional)",
                    "optional": True,
                },
                "description": {
                    "type": "string",
                    "description": "Task description (create; required)",
                    "optional": True,
                },
                "priority": {
                    "type": "string",
                    "description": "sovereign|critical|high|normal|low|idle (create/update; default normal)",
                    "optional": True,
                },
                "task_type": {
                    "type": "string",
                    "description": "execution|research|automation|analysis|... (create/update; default execution)",
                    "optional": True,
                },
                "status": {
                    "type": "string",
                    "description": "New status (update/close). Validated by the task state machine.",
                    "optional": True,
                },
                "assigned_to": {
                    "type": "array",
                    "description": "List of Task-agent ids to assign (create/update)",
                    "optional": True,
                },
                "lead_agent_id": {
                    "type": "string",
                    "description": "Lead agent id owning the task (create/update)",
                    "optional": True,
                },
                "parent_task_id": {
                    "type": "string",
                    "description": "Parent task id for hierarchical tasks (create/update)",
                    "optional": True,
                },
                "due_date": {
                    "type": "string",
                    "description": "ISO-8601 due date (create/update)",
                    "optional": True,
                },
                "progress": {
                    "type": "integer",
                    "description": "Completion percentage 0-100 (update)",
                    "optional": True,
                },
                "result_summary": {
                    "type": "string",
                    "description": "Outcome summary (update/close)",
                    "optional": True,
                },
                "outcome": {
                    "type": "string",
                    "description": "close only: 'completed' (default) or 'cancelled'",
                    "optional": True,
                },
                "status_filter": {
                    "type": "string",
                    "description": "list only: filter by status",
                    "optional": True,
                },
                "limit": {
                    "type": "integer",
                    "description": "list only: max tasks to return (default 100)",
                    "optional": True,
                },
            },
            authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx"],
        )

    # ── Schema Validation ─────────────────────────────────────────────────────────

    def _build_pydantic_model(self, parameters: Dict[str, Any]):
        """
        Convert internal parameter schema dict to a Pydantic model class.
        Caches model in tool dict for reuse.
        """
        TYPE_MAP = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "array": List[Any],
            "object": Dict[str, Any],
            "any": Any,
        }

        fields = {}
        for param_name, meta in parameters.items():
            raw_type = meta.get("type", "string")
            python_type = TYPE_MAP.get(raw_type, Any)

            is_optional = meta.get("optional", False)
            has_default = "default" in meta

            # Build field kwargs
            field_kwargs = {"description": meta.get("description", "")}

            # Handle enum
            if "enum" in meta:
                # Use Literal for enum types
                enum_values = meta["enum"]
                python_type = Literal[tuple(enum_values)]
                # Don't wrap Optional again if already handled
                if is_optional and not has_default:
                    from typing import Optional as Opt
                    python_type = Opt[python_type]

            # Handle optional with default
            if is_optional:
                if has_default:
                    default_val = meta["default"]
                    field_kwargs["default"] = default_val
                else:
                    from typing import Optional as Opt
                    python_type = Opt[python_type]
                    field_kwargs["default"] = None

            fields[param_name] = (python_type, Field(**field_kwargs))

        # Create model with extra="ignore" for forward compatibility
        model = create_model(
            f"ToolParams_{hash(tuple(sorted(fields.keys())))}",
            __config__={"extra": "ignore"},
            **fields
        )

        return model

    # ── Registration ───────────────────────────────────────────────────────────

    def register_tool(
        self,
        name: str,
        description: str,
        function: Callable,
        parameters: Dict[str, Any],
        authorized_tiers: Optional[List[str]] = None,
        timeout: Optional[float] = None,
    ) -> None:
        self.tools[name] = {
            "name":             name,
            "description":      description,
            "function":         function,
            "parameters":       parameters,
            "authorized_tiers": authorized_tiers or [],
            "timeout":          timeout,
            "pydantic_model":   self._build_pydantic_model(parameters),
        }

    # ── Queries ────────────────────────────────────────────────────────────────

    def get_tool(self, name: str) -> Optional[Dict[str, Any]]:
        return self.tools.get(name)

    def get_tool_timeout(self, name: str) -> Optional[float]:
        """Per-tool timeout override, or None to use the global default."""
        tool = self.tools.get(name)
        if tool and tool.get("timeout") is not None:
            return float(tool["timeout"])
        return None

    def list_tools(self, agent_tier: str) -> Dict[str, Any]:
        tier = self.normalize_tier(agent_tier) or agent_tier
        available: Dict[str, Any] = {}
        for name, tool in self.tools.items():
            if tier not in tool.get("authorized_tiers", []):
                continue
            if name in self.restricted_tools_for(tier):
                continue
            descriptor: Dict[str, Any] = {
                "description": tool["description"],
                "parameters":  tool["parameters"],
            }
            if tool.get("deprecated"):
                descriptor["deprecated"]         = True
                descriptor["deprecation_reason"] = tool.get("deprecation_reason")
                descriptor["replacement"]        = tool.get("replacement")
            if tool.get("is_mcp"):
                descriptor["is_mcp"]            = True
                descriptor["mcp_tier"]          = tool.get("mcp_tier")
                descriptor["mcp_server_url"]    = tool.get("mcp_server_url")
                descriptor["mcp_original_name"] = tool.get("mcp_original_name")
            available[name] = descriptor
        return available

    # ── Execution ──────────────────────────────────────────────────────────────

    def execute_tool(self, name: str, **kwargs) -> Dict[str, Any]:
        tool = self.get_tool(name)
        if not tool:
            return {"status": "error", "error": f"Tool '{name}' not found"}

        caller = kwargs.get("agent_id")
        if caller is not None:
            allowed, reason = self.is_authorized(name, caller)
            if not allowed:
                return self.tier_denial_response(name, caller, reason)

        try:
            fn = tool["function"]
            sig = inspect.signature(fn)
            has_var_kw = any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            )
            if "agent_id" in kwargs and "agent_id" not in sig.parameters and not has_var_kw:
                kwargs.pop("agent_id")
            if inspect.iscoroutinefunction(fn):
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop and loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        future = pool.submit(asyncio.run, fn(**kwargs))
                        result = future.result(timeout=60)
                else:
                    result = asyncio.run(fn(**kwargs))
            else:
                result = fn(**kwargs)
            return result
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    async def execute_tool_async(self, name: str, **kwargs) -> Dict[str, Any]:
        """Async execution with a timeout, preserving the legacy return shape.

        Delegates to run_tool_async so a hung tool cannot block forever.
        The timeout resolves to the tool's per-tool override (if any) or the
        global TOOL_TIMEOUT_DEFAULT. On success returns the raw tool result;
        on failure/timeout returns {"status": "error", "error": ...}.

        Internal injection parameters (db, agent_id) are extracted before
        schema validation and passed to run_tool_async for signature-based
        injection into the tool function.
        """
        from backend.core.tool_runner import run_tool_async
        from pydantic import ValidationError

        tool = self.get_tool(name)
        if not tool:
            return {"status": "error", "error": f"Tool '{name}' not found"}

        # Extract internal injection parameters before validation
        # These are not part of the tool's public schema
        db = kwargs.pop("db", None)
        agent_id = kwargs.pop("agent_id", None)

        if agent_id is not None:
            allowed, reason = self.is_authorized(name, agent_id)
            if not allowed:
                return self.tier_denial_response(name, agent_id, reason)

        # NEW: Validate parameters against Pydantic model
        model = tool.get("pydantic_model")
        if model is None:
            # Lazy build for tools registered before this feature
            model = self._build_pydantic_model(tool.get("parameters", {}))
            tool["pydantic_model"] = model

        strict = tool.get("strict_validation", False)
        try:
            validated = model.model_validate(kwargs, strict=strict)
            kwargs = validated.model_dump()
        except ValidationError as e:
            return {
                "status": "error",
                "error": {
                    "type": "schema_validation_error",
                    "message": f"Invalid parameters for tool '{name}'",
                    "details": e.errors(),
                }
            }

        # Execute with db and agent_id for signature-based injection
        structured = await run_tool_async(name, kwargs, use_service=False, db=db, agent_id=agent_id)
        if structured["status"] == "success":
            return structured.get("result", structured)
        return {"status": "error", "error": structured.get("error", "unknown error")}

    # ── Lifecycle helpers ──────────────────────────────────────────────────────

    def get_tool_function(self, name: str) -> Optional[Callable]:
        tool = self.tools.get(name)
        return tool["function"] if tool else None

    def update_tool_function(self, name: str, function: Callable) -> bool:
        if name not in self.tools:
            return False
        self.tools[name]["function"] = function
        return True

    def mark_deprecated(self, name: str, reason: str,
                        replacement: Optional[str] = None) -> bool:
        if name not in self.tools:
            return False
        self.tools[name]["deprecated"]         = True
        self.tools[name]["deprecation_reason"] = reason
        self.tools[name]["replacement"]        = replacement
        return True

    def unmark_deprecated(self, name: str) -> bool:
        if name not in self.tools:
            return False
        self.tools[name].pop("deprecated", None)
        self.tools[name].pop("deprecation_reason", None)
        self.tools[name].pop("replacement", None)
        return True

    def deregister_tool(self, name: str) -> bool:
        if name not in self.tools:
            return False
        del self.tools[name]
        return True

    # ── API Schema Export ──────────────────────────────────────────────────────

    def _build_props(self, tool: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """
        Convert internal parameter dict → JSON Schema properties + required list.

        Internal type names are normalised to valid JSON Schema types.
        Parameters tagged "optional": True are excluded from the required list.
        """
        TYPE_MAP: Dict[str, str] = {
            "string":  "string",
            "integer": "integer",
            "number":  "number",
            "boolean": "boolean",
            "array":   "array",
            "object":  "object",
            "any":     "string",   # broad fallback — agents stringify complex values
        }

        props: Dict[str, Any] = {}
        required: List[str] = []

        for param_name, meta in tool.get("parameters", {}).items():
            raw_type = meta.get("type", "string")
            json_type = TYPE_MAP.get(raw_type, "string")

            prop: Dict[str, Any] = {
                "type":        json_type,
                "description": meta.get("description", ""),
            }
            if "enum" in meta:
                prop["enum"] = meta["enum"]

            props[param_name] = prop

            if not meta.get("optional", False):
                required.append(param_name)

        return props, required

    def to_openai_tools(self, tier: str) -> List[Dict[str, Any]]:
        """
        Export tier-filtered tools in OpenAI function-calling format.

        Compatible with OpenAI, Groq, Mistral, Together, Fireworks, DeepSeek,
        Moonshot, Azure, Gemini (OpenAI-compat), Ollama, llama.cpp, LM Studio.
        Deprecated tools are excluded.
        """
        norm_tier = self.normalize_tier(tier) or tier
        result: List[Dict[str, Any]] = []
        for name, tool in self.tools.items():
            if norm_tier not in tool.get("authorized_tiers", []):
                continue
            if name in self.restricted_tools_for(norm_tier):
                continue
            if tool.get("deprecated"):
                continue
            props, required = self._build_props(tool)
            result.append({
                "type": "function",
                "function": {
                    "name":        name,
                    "description": tool.get("description", ""),
                    "parameters": {
                        "type":       "object",
                        "properties": props,
                        "required":   required,
                    },
                },
            })
        return result

    def to_anthropic_tools(self, tier: str) -> List[Dict[str, Any]]:
        """
        Export tier-filtered tools in Anthropic input_schema format.

        Used exclusively by AnthropicProvider.generate_with_tools().
        Deprecated tools are excluded.
        """
        norm_tier = self.normalize_tier(tier) or tier
        result: List[Dict[str, Any]] = []
        for name, tool in self.tools.items():
            if norm_tier not in tool.get("authorized_tiers", []):
                continue
            if name in self.restricted_tools_for(norm_tier):
                continue
            if tool.get("deprecated"):
                continue
            props, required = self._build_props(tool)
            result.append({
                "name":        name,
                "description": tool.get("description", ""),
                "input_schema": {
                    "type":       "object",
                    "properties": props,
                    "required":   required,
                },
            })
        return result


# Global registry instance (lazy to avoid import-time circular dependencies
# via backend.tools.governance_tool -> ... -> agent_orchestrator -> tool_registry)
class _LazyToolRegistry:
    _instance = None

    def __getattr__(self, name):
        if _LazyToolRegistry._instance is None:
            _LazyToolRegistry._instance = ToolRegistry()
        return getattr(_LazyToolRegistry._instance, name)


tool_registry = _LazyToolRegistry()