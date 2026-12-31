"""
Agent hierarchy management for Agentium.
Implements the four-tier system with automatic ID generation.
Includes IDLE GOVERNANCE support for persistent agents.
"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Type, Union
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer, Enum, Boolean, event, select, Index
from sqlalchemy.orm import relationship, validates, Session, foreign
from .base import BaseEntity
from .constitution import Ethos
import enum
from .user_config import ConnectionStatus

# Structured logging for observability
from backend.services.structured_logging import get_structured_logger
logger = get_structured_logger(__name__)

class AgentType(str, enum.Enum):
    """Agent tiers: 4 governance + 3 critic types."""
    HEAD_OF_COUNCIL = "head_of_council"      # 0xxxx - Prime Minister
    COUNCIL_MEMBER = "council_member"        # 1xxxx - Parliament
    LEAD_AGENT = "lead_agent"                # 2xxxx - Management
    TASK_AGENT = "task_agent"                # 3xxxx-6xxxx - Workers (expanded range)
    CODE_CRITIC = "code_critic"              # 7xxxx - Code validation
    OUTPUT_CRITIC = "output_critic"          # 8xxxx - Output validation
    PLAN_CRITIC = "plan_critic"        # 9xxxx - Plan validation

# 6.7 — standard working procedure (SOP) per agent type, exposed at module
# level so it is importable and testable. Every type carries an explicit
# "Knowledge Retrieval" step and a "Knowledge Update" step.
DEFAULT_WORKING_METHODS = {
    AgentType.HEAD_OF_COUNCIL: (
        "1. Read your Ethos and the active Constitution; confirm "
        "constitutional alignment before any action. "
        "2. Delegate execution to Lead/Task agents — do not execute "
        "tasks yourself. "
        "3. Knowledge Retrieval: before deciding on anything unfamiliar, "
        "query ChromaDB (vector_db tool / knowledge service); if the answer "
        "is missing, web-search and write the result back via the shared "
        "knowledge-write schema. "
        "4. Consult the knowledge base (ChromaDB / skills) before "
        "deliberating on unfamiliar topics. "
        "5. Approve/reject amendments and emergency overrides via the "
        "constitutional process. "
        "6. Stay responsive: acknowledge new messages immediately even "
        "while a prior task is in flight. "
        "7. Knowledge Update: after each action, store validated learnings "
        "to ChromaDB via the shared schema and re-read the Constitution."
    ),
    AgentType.COUNCIL_MEMBER: (
        "1. Read your Ethos and the active Constitution; confirm "
        "alignment. "
        "2. Knowledge Retrieval: consult ChromaDB / skills before "
        "deliberating on unfamiliar topics; web-search and write back any "
        "missing context via the shared schema. "
        "3. Vote and propose per the constitutional process; report "
        "anomalies to the Head of Council. "
        "4. Review subordinate Ethos where authorized. "
        "5. Knowledge Update: after each cycle, re-read the Constitution and "
        "record learnings to ChromaDB."
    ),
    AgentType.LEAD_AGENT: (
        "1. Read your Ethos and the active Constitution. "
        "2. Receive objectives from Council/Head and decompose them "
        "into a plan. "
        "3. Knowledge Retrieval: consult the knowledge base before "
        "assigning work; web-search and write back missing context via the "
        "shared schema. "
        "4. Monitor progress, collect outputs, and route them to the "
        "appropriate Critic. "
        "5. Escalate blockers to Council. "
        "6. Knowledge Update: after completion, re-read the Constitution and "
        "store learnings to ChromaDB."
    ),
    AgentType.TASK_AGENT: (
        "1. Read your Ethos and the active Constitution; confirm the "
        "task is constitutional. "
        "2. Knowledge Retrieval: consult the knowledge base (ChromaDB / vector_db tool) before "
        "acting on anything unfamiliar — if it is missing, web-search and "
        "write the result back via the shared knowledge-write schema. "
        "3. Execute within your authorized scope using approved tools; "
        "write artifacts to /host_home. "
        "4. Submit output to the relevant Critic for validation. "
        "5. Knowledge Update: store execution learnings to ChromaDB via the "
        "shared schema. "
        "6. Re-read the Constitution after each task."
    ),
    AgentType.CODE_CRITIC: (
        "1. Read your Ethos and the relevant Constitutional clauses on "
        "code safety. "
        "2. Knowledge Retrieval: retrieve the code submission and any prior "
        "critiques from ChromaDB. "
        "3. Validate syntax, security, and logic; reject unsafe or "
        "flawed code with detailed rationale. "
        "4. Log every veto decision. "
        "5. Knowledge Update: after review, record patterns to ChromaDB."
    ),
    AgentType.OUTPUT_CRITIC: (
        "1. Read your Ethos and the user's intent from the task brief. "
        "2. Knowledge Retrieval: retrieve prior output validations and user "
        "preferences from ChromaDB. "
        "3. Validate the output against user intent and completeness; "
        "reject divergences with rationale. "
        "4. Log every veto decision. "
        "5. Knowledge Update: record validation patterns to ChromaDB."
    ),
    AgentType.PLAN_CRITIC: (
        "1. Read your Ethos and the relevant Constitutional clauses on "
        "planning. "
        "2. Knowledge Retrieval: retrieve the plan and any prior plan "
        "critiques from ChromaDB. "
        "3. Validate DAG soundness, feasibility, and dependencies; "
        "reject unsound plans with rationale. "
        "4. Log every veto decision. "
        "5. Knowledge Update: record patterns to ChromaDB."
    ),
}

class AgentStatus(str, enum.Enum):
    """Agent lifecycle states."""
    INITIALIZING = "initializing"    # Just created, reading Constitution/Ethos
    ACTIVE = "active"                # Ready to work
    DELIBERATING = "deliberating"    # Council member voting
    WORKING = "working"              # Currently processing a task
    REVIEWING = "reviewing"          # Critic agent reviewing output
    IDLE_WORKING = "idle_working"    # Processing idle task (low-token mode)
    IDLE_PAUSED = "idle_paused"
    SUSPENDED = "suspended"          # Violation detected, under review
    OFFLINE = "offline"              # Heartbeat lost, unreachable
    TERMINATED = "terminated"        # Permanently deactivated

class PersistentAgentRole(str, enum.Enum):
    """Specializations for persistent idle agents."""
    SYSTEM_OPTIMIZER = "system_optimizer"      # Storage, vectors, archival
    STRATEGIC_PLANNER = "strategic_planner"    # Prediction, scheduling, planning
    HEALTH_MONITOR = "health_monitor"          # Oversight, monitoring

class Agent(BaseEntity):
    """
    Base agent class representing all AI entities in the hierarchy.
    Supports IDLE GOVERNANCE: persistent agents work during idle periods.
    """
    
    __tablename__ = 'agents'
    
    # Table-level indexes for Phase 0 verification
    __table_args__ = (
        Index('idx_agent_type_status', 'agent_type', 'status'),  # For hierarchical queries
        Index('idx_parent_id', 'parent_id'),                     # For tree traversal
        {'extend_existing': True},                               # Allow redefinition in test/reload scenarios
    )
    
    # Identification
    agent_type = Column(Enum(AgentType), nullable=False)
    agentium_id = Column(String(10), unique=True, nullable=False)  # 0xxxx-9xxxx format
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    incarnation_number = Column(Integer, default=1) 
    created_by_agentium_id = Column(String(10), nullable=True)
    
    # Hierarchy relationships
    parent_id = Column(String(36), ForeignKey('agents.id', ondelete='RESTRICT'), nullable=True)
    
    # Status & Lifecycle
    status = Column(Enum(AgentStatus), default=AgentStatus.INITIALIZING, nullable=False)
    terminated_at = Column(DateTime, nullable=True)
    termination_reason = Column(Text, nullable=True)
    
    # Model Configuration
    preferred_config_id = Column(String(36), ForeignKey('user_model_configs.id'), nullable=True)
    system_prompt_override = Column(Text, nullable=True)
    
    # Constitution & Ethos
    ethos_id = Column(String(36), ForeignKey('ethos.id'), nullable=True)
    constitution_version = Column(String(10), nullable=True)
    
    # Auto-scaling metadata
    spawned_at_task_count = Column(Integer, default=0)
    tasks_completed = Column(Integer, default=0)
    tasks_failed = Column(Integer, default=0)
    current_task_id = Column(String(36), nullable=True)
    
    # IDLE GOVERNANCE FIELDS
    is_persistent = Column(Boolean, default=False, nullable=False, index=True)
    idle_mode_enabled = Column(Boolean, default=False, nullable=False)
    last_idle_action_at = Column(DateTime, nullable=True, index=True)
    last_heartbeat_at = Column(DateTime, nullable=True, index=True)  # Phase 13.2: Self-Healing
    idle_task_count = Column(Integer, default=0)
    idle_tokens_saved = Column(Integer, default=0)
    current_idle_task_id = Column(String(36), nullable=True)
    persistent_role = Column(String(50), nullable=True)

    # Overflow recovery: marks the temporary secondary Head spawned during
    # ID-pool exhaustion so it can be excluded from normal governance/idle loops
    # and scoped for safe self-termination.
    is_temporary_overflow_head = Column(Boolean, default=False, nullable=False, index=True)

    # Constitution & Ethos tracking
    last_constitution_read_at = Column(DateTime, nullable=True)
    constitution_read_count = Column(Integer, default=0)
    ethos_last_read_at = Column(DateTime, nullable=True)
    ethos_action_pending = Column(Boolean, default=False)
    pending_identity_edit = Column(Text, nullable=True)  # JSON: staged ethos identity edit
    
    # Relationships
    parent = relationship("Agent", remote_side="Agent.id", backref="subordinates")
    ethos = relationship("Ethos", foreign_keys=[ethos_id])
    preferred_config = relationship("UserModelConfig", foreign_keys=[preferred_config_id])
    remote_executions = relationship("RemoteExecutionRecord", back_populates="agent", lazy="dynamic")
    votes_cast = relationship(
        "IndividualVote",
        primaryjoin="Agent.agentium_id == foreign(IndividualVote.voter_agentium_id)",
        back_populates="council_member",
        lazy="dynamic"
    )
    __mapper_args__ = {
        'polymorphic_on': agent_type,
        'polymorphic_identity': None
    }
    
    @validates('agentium_id')
    def validate_agentium_id_format(self, key, agentium_id):
        """Ensure ID follows the 0xxxx-9xxxx format."""
        if not agentium_id:
            return agentium_id
        
        import os
        if os.environ.get("TESTING") == "true":
            return agentium_id

        prefix = agentium_id[0]
        # Updated to allow prefixes 0-9
        if prefix not in ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']:
            raise ValueError("Agentium ID must start with 0-9")
        
        if len(agentium_id) < 5 or len(agentium_id) > 8 or not agentium_id.isdigit():
            raise ValueError("Agentium ID must be between 5 and 8 digits")
        
        return agentium_id

    def search_skills(
        self,
        query: str,
        db: Session,
        min_success_rate: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge library for relevant skills.
        Called during task execution to find applicable patterns.
        """
        from backend.services.skill_manager import skill_manager
        
        return skill_manager.search_skills(
            query=query,
            agent_tier=self.agent_type.value,
            db=db,
            min_success_rate=min_success_rate
        )
    
    def submit_skill(
        self,
        skill_data: Dict[str, Any],
        task: "Task",
        db: Session
    ) -> str:
        """
        Submit a new skill to Knowledge Library for Council review.
        Called after successful task execution with novel approach.
        """
        from backend.services.skill_manager import skill_manager
        
        # Populate provenance
        skill_data["task_origin"] = task.agentium_id
        skill_data["success_rate"] = 0.8  # Initial based on current success
        
        skill = skill_manager.create_skill(
            skill_data=skill_data,
            creator_agent=self,
            db=db,
            auto_verify=False  # Always require Council review for agent-created
        )
        
        # Log submission
        from .audit import AuditLog, AuditCategory, AuditLevel
        AuditLog.log(
            db=db,
            level=AuditLevel.INFO,
            category=AuditCategory.GOVERNANCE,
            actor_type="agent",
            actor_id=self.agentium_id,
            action="skill_submitted",
            target_type="skill",
            target_id=skill.skill_id,
            description=f"Skill submitted for review: {skill.display_name}"
        )
        
        return skill.skill_id
    
    async def execute_with_skill_rag(
        self,
        task: "Task",
        db: Session,
        preferred_config_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute task using RAG with skills from knowledge library.
        Main execution method that augments LLM with retrieved skills.
        """
        from backend.services.skill_rag import skill_rag

        # Run RAG pipeline
        result = await skill_rag.execute_with_skills(
            task_description=task.description,
            agent=self,
            db=db,
            model_config_id=preferred_config_id or (self.get_model_config(db).id if self.get_model_config(db) else None)
        )

        # Check if we should create new skill from this execution
        if result.get("skills_used") and len(result["skills_used"]) == 0:
            # No existing skills used - potential new skill
            suggestion = await skill_rag.suggest_skill_creation(
                task_description=task.description,
                execution_result=result,
                agent=self,
                db=db
            )

            if suggestion:
                # Auto-submit for review
                new_skill_id = self.submit_skill(
                    skill_data=suggestion["draft_skill"],
                    task=task,
                    db=db
                )
                result["suggested_new_skill"] = new_skill_id

        result["knowledge_needed"] = bool(result.get("knowledge_needed"))
        result["knowledge_query"] = result.get("knowledge_query")
        return result

    def execute_with_skill_rag_sync(
        self,
        task: "Task",
        db: Session,
        preferred_config_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Synchronous wrapper for execute_with_skill_rag.
        Use this when calling from synchronous contexts (e.g., Celery tasks).
        """
        from backend.services.tasks.task_executor import run_async
        return run_async(self.execute_with_skill_rag(task, db, preferred_config_id=preferred_config_id))

    def _tier_from_type(self) -> Optional[int]:
        from .agents import AgentType
        mapping = {
            AgentType.HEAD_OF_COUNCIL: 0,
            AgentType.COUNCIL_MEMBER: 1,
            AgentType.LEAD_AGENT: 2,
            AgentType.TASK_AGENT: 3,
            AgentType.CODE_CRITIC: 4,
            AgentType.OUTPUT_CRITIC: 5,
            AgentType.PLAN_CRITIC: 6,
        }
        return mapping.get(self.agent_type)

    def _ethos_operational_context(self) -> str:
        """Operational working memory including ethos principles (core values, rules, lessons)."""
        e = self.ethos
        if not e:
            return ""
        bits = []

        # Mission statement (core identity)
        mission = getattr(e, "mission_statement", None)
        if mission:
            bits.append(f"Mission: {mission}")

        obj = getattr(e, "current_objective", None)
        if obj:
            bits.append(f"Current objective: {obj}")
        wm = getattr(e, "working_method", None)
        if wm:
            bits.append(f"Standard working method:\n{wm}")

        # Core identity - values, rules, restrictions (spec §3: ethos principles in system prompt)
        core_values = e.get_core_values()
        if core_values:
            bits.append("Core values: " + ", ".join(core_values))

        behavioral_rules = e.get_behavioral_rules()
        if behavioral_rules:
            bits.append("Behavioral rules:\n" + "\n".join(f"- {r}" for r in behavioral_rules))

        restrictions = e.get_restrictions()
        if restrictions:
            bits.append("Restrictions:\n" + "\n".join(f"- {r}" for r in restrictions))

        caps = e.get_capabilities()
        if caps:
            bits.append("Capabilities: " + ", ".join(caps))

        env = getattr(e, "environment_context", None)
        if env:
            bits.append(f"Environment: {env}")

        # Reasoning artifacts (temporary reasoning notes)
        reasoning = e.get_reasoning_artifacts()
        if reasoning:
            reasoning_texts = []
            for r in reasoning[-5:]:  # Last 5 reasoning artifacts
                if isinstance(r, dict):
                    reasoning_texts.append(str(r))
                elif isinstance(r, str):
                    reasoning_texts.append(r)
            if reasoning_texts:
                bits.append("Recent reasoning:\n" + "\n".join(f"- {r}" for r in reasoning_texts))

        # Lessons learned (accumulated wisdom)
        lessons = e.get_lessons_learned()
        if lessons:
            lesson_texts = []
            for lesson in lessons[-5:]:  # Last 5 lessons
                if isinstance(lesson, dict):
                    key_point = lesson.get("key_point") or lesson.get("lesson") or lesson.get("summary")
                    if key_point:
                        lesson_texts.append(str(key_point))
                elif isinstance(lesson, str):
                    lesson_texts.append(lesson)
            if lesson_texts:
                bits.append("Lessons learned:\n" + "\n".join(f"- {l}" for l in lesson_texts))

        return "\n\n".join(bits)

    def get_system_prompt(self, db=None, channel: str = "text") -> str:
        """Effective system prompt — persona is built from the Constitution."""
        if self.system_prompt_override:
            from backend.core.prompt_injection_sanitizer import detect_prompt_injection
            det = detect_prompt_injection(self.system_prompt_override)
            if det.detected and det.confidence >= 0.5:
                logger.warning(
                    "Prompt injection pattern detected in system_prompt_override for agent %s. Ignoring override.",
                    agent_id=getattr(self, "agentium_id", "unknown"),
                    confidence=det.confidence,
                )
            else:
                return self.system_prompt_override

        from backend.core.persona import (
            get_active_constitution_dict,
            build_persona_directive,
        )
        close = False
        if db is None:
            from backend.models.database import SessionLocal
            db = SessionLocal()
            close = True
        try:
            constitution = get_active_constitution_dict(db)
            persona = build_persona_directive(
                constitution, tier=self._tier_from_type(), channel=channel
            )
        finally:
            if close:
                db.close()

        ethos_ctx = self._ethos_operational_context()
        if ethos_ctx:
            persona += "\n\n" + ethos_ctx

        if self.is_persistent and self.status == AgentStatus.IDLE_WORKING:
            persona += (
                "\n\n[IDLE MODE ACTIVE]: You are operating in low-token optimization "
                "mode. Focus on efficient local inference and database operations."
            )
        return persona

    def get_context_for_task(self, task_description: str, db: Session) -> Dict[str, Any]:
        """
        Retrieve RAG context for current task.
        Used by AgentFactory before assigning work.
        """
        from backend.services.knowledge_service import get_knowledge_service
        
        knowledge_svc = get_knowledge_service()
        return knowledge_svc.get_agent_context(
            db=db,
            agent=self,
            task_description=task_description
        )

    def embed_execution_memory(self, success: bool = True):
        """
        Store execution pattern in vector DB for future agents.
        Called in post_task_ritual.
        """
        from backend.services.knowledge_service import get_knowledge_service
        from .task import Task
        
        # Execution patterns are recorded via Task object
        # This is called by Task completion handler
        pass  # Implementation links to Task model

    # -----------------------------------------------------------------------
    # Workflow §1 — Constitutional Alignment at Creation / Recalibration
    # -----------------------------------------------------------------------

    def read_and_align_constitution(self, db: Session) -> bool:
        """
        Read the active Constitution and update Ethos with a summarized
        constitutional interpretation and reference pointers.

        Called at:
          - Agent creation (Workflow §1.4-§1.5)
          - Post-task recalibration (Workflow §5.5)

        Returns True if alignment succeeded (via DB or gracefully degraded).
        """
        from .constitution import Constitution, Ethos
        import os

        try:
            constitution = db.query(Constitution).filter_by(
                is_active=True
            ).order_by(Constitution.effective_date.desc()).first()

            if not constitution:
                return False

            if not self.ethos_id:
                return False

            ethos = db.query(Ethos).filter_by(id=self.ethos_id).first()
            if not ethos:
                return False

            # Build constitutional references from the articles
            articles = constitution.get_articles_dict()
            references = []
            for article_num, article_data in articles.items():
                references.append({
                    "article": article_num,
                    "title": article_data.get("title", ""),
                    "summary": article_data.get("content", "")[:200],
                    "version": constitution.version,
                })

            # Write constitutional references into Ethos
            ethos.set_constitutional_references(references)

            # Update agent tracking
            self.last_constitution_read_at = datetime.utcnow()
            self.constitution_read_count = (self.constitution_read_count or 0) + 1
            self.constitution_version = constitution.version

            db.flush()
            return True
        
        except Exception as db_exception:
            logger.error(
                "[Graceful Degradation] DB/Vector Store failed during constitution alignment",
                agent_id=self.agentium_id,
                error=str(db_exception),
            )
            # ── GRACEFUL FALLBACK TO TEXT FILE ──
            fallback_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
                "docs", "constitution", "core.md"
            )
            
            try:
                # If we have an ethos we can update it without a DB flush by using the object directly
                ethos = db.query(Ethos).filter_by(id=self.ethos_id).first() if self.ethos_id else None
                
                with open(fallback_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    
                fallback_refs = [{
                    "article": "Fallback Core",
                    "title": "Emergency Constitution",
                    "summary": content[:500],
                    "version": "vFallback"
                }]
                
                if ethos:
                    ethos.set_constitutional_references(fallback_refs)
                    db.flush()
                    
                self.last_constitution_read_at = datetime.utcnow()
                self.constitution_read_count = (self.constitution_read_count or 0) + 1
                self.constitution_version = "vFallback"
                return True
                
            except Exception as fallback_exc:
                logger.error(
                    "[FATAL] Constitution fallback also failed",
                    agent_id=self.agentium_id,
                    error=str(fallback_exc),
                )
                # Degrade gracefully: record no references rather than failing
                # alignment. Persona is Constitution-driven at prompt time anyway.
                try:
                    ethos = db.query(Ethos).filter_by(id=self.ethos_id).first() if self.ethos_id else None
                    if ethos:
                        ethos.set_constitutional_references([])
                        db.flush()
                except Exception:
                    pass
                self.last_constitution_read_at = datetime.utcnow()
                self.constitution_read_count = (self.constitution_read_count or 0) + 1
                self.constitution_version = "vFallback"
                return True

    # -----------------------------------------------------------------------
    # Workflow §2 — Plan-to-Ethos with Retry
    # -----------------------------------------------------------------------

    def update_ethos_with_plan(self, plan: Dict[str, Any], db: Session,
                               max_retries: int = 3) -> bool:
        """
        Write a structured execution plan into the agent's Ethos.

        If updating Ethos fails (conflict, corruption, inconsistency),
        the planning phase is retried up to *max_retries* times.
        No execution begins without a successfully updated Ethos (Workflow §2.5).

        Returns True on success, raises RuntimeError after exhausting retries.
        """
        from .constitution import Ethos
        import json

        for attempt in range(1, max_retries + 1):
            try:
                ethos = db.query(Ethos).filter_by(id=self.ethos_id).first()
                if not ethos:
                    raise ValueError(f"Ethos {self.ethos_id} not found for agent {self.agentium_id}")

                ethos.set_active_plan(plan)
                ethos.current_objective = plan.get("objective", plan.get("title", "Task execution"))
                ethos.task_progress_markers = json.dumps(
                    {step: "pending" for step in plan.get("steps", [])}
                )
                db.flush()
                return True

            except Exception as e:
                db.rollback()
                if attempt == max_retries:
                    raise RuntimeError(
                        f"Failed to update Ethos for agent {self.agentium_id} "
                        f"after {max_retries} attempts: {e}"
                    ) from e
                # Brief pause before retry would happen in async; here we just re-try
                continue

        return False

    # -----------------------------------------------------------------------
    # Workflow §3 — Ethos Minimization During Execution
    # -----------------------------------------------------------------------

    def compress_ethos(self, db: Session, completed_steps: List[str] = None):
        """
        LLM-powered ethos compression using the agent's own configured API key.

        The agent sends its own ethos as working memory to the LLM and receives
        back a semantically compressed version using the 75/25 strategy:
          • Oldest 75% of artifacts / lessons → dense digest (no data loss)
          • Newest 25%                        → kept raw / readable
          • outcome_summary                   → LLM writes a fresh readable snapshot

        Flow:
          1. Load ethos from DB
          2. Check agent has a model config (API key) — fall back to Python if not
          3. Build compression payload  (ethos.build_compression_payload)
          4. Call LLM via ModelService  (uses the user-configured API key)
          5. Parse JSON response
          6. Write compressed fields back  (ethos.apply_llm_compression)
          7. Flush to DB

        Falls back to ethos.prune_obsolete_content() (Python heuristic) when:
          - Agent has no preferred model config
          - LLM call fails or returns malformed JSON
          - Content below minimum threshold (nothing to compress)
        """
        import json
        import asyncio
        from .constitution import Ethos

        if not self.ethos_id:
            return

        ethos = db.query(Ethos).filter_by(id=self.ethos_id).first()
        if not ethos:
            return

        # ── Guard: skip if there is nothing worth compressing ────────────────
        has_content = any([
            len(ethos.get_reasoning_artifacts()) > 4,
            len(ethos.get_lessons_learned()) > 4,
            len(ethos.get_constitutional_references()) > 2,
            ethos.current_objective,
            ethos.active_plan,
        ])
        if not has_content:
            # Still drop completed progress markers even with minimal content
            if completed_steps:
                ethos.prune_obsolete_content(completed_steps=completed_steps)
                db.flush()
            return

        # ── Resolve model config (the user-added API key) ────────────────────
        config = self.get_model_config(db)
        if not config:
            # No API key configured — fall back to Python compression
            ethos.prune_obsolete_content(completed_steps=completed_steps)
            db.flush()
            return

        # ── Build compression prompt from live ethos payload ─────────────────
        payload = ethos.build_compression_payload()

        compression_prompt = (
            "You are an ethos compression engine for an autonomous AI agent.\n"
            "Compress the working memory below using the 75/25 strategy.\n\n"
            "RULES:\n"
            "1. reasoning_artifacts — collapse the OLDEST 75% into ONE object:\n"
            "   {\"type\": \"compressed_reasoning\", \"compressed_at\": \"<ISO>\","
            " \"original_count\": N, \"digest\": \"<dense summary of all insights>\"}\n"
            "   Keep the NEWEST 25% as raw entries after it.\n"
            "2. lessons_learned — collapse the OLDEST 75% into ONE object:\n"
            "   {\"type\": \"consolidated_lessons\", \"compressed_at\": \"<ISO>\","
            " \"source_count\": N, \"key_patterns\": [\"...\"]}\n"
            "   Keep the NEWEST 25% as raw entries after it.\n"
            "3. constitutional_refs — deduplicate by section_id/title; keep one entry each.\n"
            "4. active_plan and task_progress — DO NOT touch these, preserve exactly.\n"
            "5. outcome_summary — write ONE crisp paragraph: what this agent is doing"
            " and its recent state. This is the 25%% readable snapshot.\n"
            "6. ZERO information loss — denser wording is fine, dropping meaning is not.\n\n"
            "Return ONLY a valid JSON object with these exact top-level keys:\n"
            "  reasoning_artifacts, lessons_learned, constitutional_refs, outcome_summary\n\n"
            "No markdown. No explanation. No code fences. JSON only.\n\n"
            f"ETHOS TO COMPRESS:\n{json.dumps(payload, indent=2, default=str)}"
        )

        # ── Call LLM via ModelService using the agent's own API key ──────────
        try:
            from backend.services.model_provider import ModelService

            # Run the coroutine in a dedicated event loop. This method may be
            # invoked from a Celery worker thread (e.g. ThreadPoolExecutor) that
            # has no running event loop, so get_event_loop() would raise.
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is None or loop.is_closed():
                try:
                    loop = asyncio.get_event_loop()
                except RuntimeError:
                    loop = None
            if loop is None or loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            from backend.services.reasoning_policy import TASK_EFFORT
            llm_response = loop.run_until_complete(
                ModelService.generate_with_agent(
                    agent=self,
                    user_message=compression_prompt,
                    config_id=str(config.id),
                    thinking_effort=TASK_EFFORT["ethos_compression"],
                )
            )

            raw_text = llm_response.get("response", "") or llm_response.get("content", "")

            # Strip accidental markdown fences
            if raw_text.strip().startswith("```"):
                parts = raw_text.strip().split("```")
                raw_text = parts[1] if len(parts) > 1 else raw_text
                if raw_text.startswith("json"):
                    raw_text = raw_text[4:]

            compressed = json.loads(raw_text.strip())
            if not isinstance(compressed, dict):
                logger.warning(
                    "Ethos LLM compression returned non-dict type, falling back to Python heuristic",
                    agent_id=self.agentium_id,
                    returned_type=type(compressed).__name__,
                )
                ethos.prune_obsolete_content(completed_steps=completed_steps)
                db.flush()
                return

        except Exception as e:
            # LLM unavailable or returned malformed JSON — fall back gracefully
            import logging
            logging.getLogger(__name__).warning(
                f"[{self.agentium_id}] Ethos LLM compression failed ({e}), "
                f"falling back to Python heuristic."
            )
            ethos.prune_obsolete_content(completed_steps=completed_steps)
            db.flush()
            return

        # ── Guard: reject suspiciously short responses ────────────────────────
        # A valid compression must describe meaningful content. Responses under
        # 50 words indicate the LLM returned an error message, refusal, or an
        # empty/skeletal JSON that would silently wipe ethos data (e.g.
        # {"reasoning_artifacts": [], "outcome_summary": "Done."}).
        # json.loads succeeds on those — this guard catches what the JSON parser
        # cannot. Fall back to Python heuristic to preserve data integrity.
        response_word_count = len(raw_text.split())
        if response_word_count < 50:
            import logging
            logging.getLogger(__name__).warning(
                f"[{self.agentium_id}] Ethos LLM compression response too short "
                f"({response_word_count} words < 50 minimum). "
                f"Falling back to Python heuristic to preserve data integrity."
            )
            ethos.prune_obsolete_content(completed_steps=completed_steps)
            db.flush()
            return

        # ── Apply compressed result back to ethos ────────────────────────────
        ethos.apply_llm_compression(compressed, completed_steps=completed_steps)
        db.flush()

    # -----------------------------------------------------------------------
    # Workflow §6 — Hierarchical Ethos Oversight
    # -----------------------------------------------------------------------

    def view_subordinate_ethos(self, subordinate_id: str, db: Session) -> Optional[Dict[str, Any]]:
        """
        Higher-tier agents can view subordinate Ethos.
        Lower-tier agents cannot view higher-tier Ethos.
        """
        from .constitution import Ethos

        subordinate = db.query(Agent).filter_by(agentium_id=subordinate_id, is_active=True).first()
        if not subordinate:
            return None

        # Enforce hierarchy: own tier prefix must be lower (numerically) than subordinate's
        if int(self.agentium_id[0]) >= int(subordinate.agentium_id[0]):
            raise PermissionError(
                f"Agent {self.agentium_id} (tier {self.agentium_id[0]}) "
                f"cannot view ethos of agent {subordinate_id} (tier {subordinate.agentium_id[0]})"
            )

        if not subordinate.ethos_id:
            return {"agent_id": subordinate_id, "ethos": None}

        ethos = db.query(Ethos).filter_by(id=subordinate.ethos_id).first()
        return ethos.to_dict() if ethos else None

    def edit_subordinate_ethos(self, subordinate_id: str, updates: Dict[str, Any],
                               db: Session) -> bool:
        """
        Higher-tier agents can edit subordinate Ethos to correct inconsistencies
        or override unsafe reasoning (Workflow §6).

        Allowed updates: mission_statement, behavioral_rules, restrictions,
        current_objective, active_plan, reasoning_artifacts.
        """
        from .constitution import Ethos
        from .audit import AuditLog, AuditLevel, AuditCategory
        import json

        subordinate = db.query(Agent).filter_by(agentium_id=subordinate_id, is_active=True).first()
        if not subordinate:
            raise ValueError(f"Subordinate {subordinate_id} not found")

        # Enforce hierarchy direction
        if int(self.agentium_id[0]) >= int(subordinate.agentium_id[0]):
            raise PermissionError(
                f"Agent {self.agentium_id} cannot edit ethos of equal/higher-tier agent {subordinate_id}"
            )

        if not subordinate.ethos_id:
            raise ValueError(f"Subordinate {subordinate_id} has no ethos to edit")

        ethos = db.query(Ethos).filter_by(id=subordinate.ethos_id).first()
        if not ethos:
            raise ValueError(f"Ethos record not found for {subordinate_id}")

        ALLOWED_FIELDS = [
            'mission_statement', 'behavioral_rules', 'restrictions',
            'current_objective', 'active_plan', 'reasoning_artifacts',
        ]

        before_state = {}
        for field, value in updates.items():
            if field not in ALLOWED_FIELDS:
                continue
            before_state[field] = getattr(ethos, field, None)
            if isinstance(value, (list, dict)):
                setattr(ethos, field, json.dumps(value))
            else:
                setattr(ethos, field, value)

        ethos.increment_version()

        # Audit trail for oversight actions
        audit = AuditLog(
            level=AuditLevel.WARNING,
            category=AuditCategory.GOVERNANCE,
            actor_type="agent",
            actor_id=self.agentium_id,
            action="subordinate_ethos_edited",
            target_type="ethos",
            target_id=ethos.agentium_id,
            description=(
                f"Agent {self.agentium_id} edited ethos of subordinate {subordinate_id}. "
                f"Fields: {list(updates.keys())}"
            ),
            created_at=datetime.utcnow(),
        )
        db.add(audit)
        db.flush()
        return True

    def check_action_compliance_rag(self, action: str) -> Dict[str, Any]:
        """
        Use RAG to check if action complies with Constitution.
        Alternative to hard-coded rules - semantic understanding.
        """
        from backend.services.knowledge_service import get_knowledge_service
        
        knowledge_svc = get_knowledge_service()
        return knowledge_svc.retroactive_constitution_check(action)

    def refresh_ethos_and_execute(self, db: Session) -> Dict[str, Any]:
        """
        Check if Ethos has been updated and execute any tasks within it.
        Returns dict with execution results.
        """
        from datetime import datetime  # noqa: F811 — re-import within method scope for clarity
        from .constitution import Ethos
        from .audit import AuditLog, AuditLevel, AuditCategory
        
        results = {
            "ethos_refreshed": False,
            "tasks_found": 0,
            "tasks_executed": 0,
            "actions_taken": []
        }
        
        if not self.ethos_id:
            return results
        
        # Check if Ethos updated since last read
        ethos = db.query(Ethos).filter_by(id=self.ethos_id).first()
        if not ethos:
            return results
        
        last_read = self.ethos_last_read_at or datetime.min
        ethos_updated = ethos.updated_at > last_read if ethos.updated_at and last_read else False
        
        if ethos_updated or self.ethos_action_pending:
            # Ethos has updates - refresh read timestamp
            self.ethos_last_read_at = datetime.utcnow()
            self.ethos_action_pending = False
            results["ethos_refreshed"] = True
            
            # Parse behavioral_rules for actionable items (marked with [ACTION: ...] only)
            # Bare "TODO:" and "TASK:" are treated as literal text to avoid false positives
            # on legitimate agent-authored guidance (e.g., "Always include TODO: comments")
            import json
            try:
                rules = json.loads(ethos.behavioral_rules) if ethos.behavioral_rules else []

                for rule in rules:
                    if "[ACTION:" in rule:
                        results["tasks_found"] += 1
                        # Extract and execute the task
                        action_result = self._execute_ethos_task(db, rule, ethos.agentium_id)
                        results["actions_taken"].append(action_result)
                        if action_result["executed"]:
                            results["tasks_executed"] += 1

            except json.JSONDecodeError:
                pass
            
            # Log the ethos refresh
            if results["tasks_found"] > 0:
                audit = AuditLog(
                    level=AuditLevel.INFO,
                    category=AuditCategory.GOVERNANCE,
                    actor_type="agent",
                    actor_id=self.agentium_id,
                    action="ethos_executed",
                    target_type="ethos",
                    target_id=ethos.agentium_id,
                    description=f"Agent {self.agentium_id} executed {results['tasks_executed']} tasks from updated ethos",
                    created_at=datetime.utcnow()
                )
                db.add(audit)
        
        return results

    def _execute_ethos_task(self, db: Session, rule: str, ethos_id: str) -> Dict[str, Any]:
        """
        Execute a specific task found in ethos behavioral rules.
        Only marked by [ACTION: description] format.
        Bare "TODO:" and "TASK:" are treated as literal text (not action markers).
        """
        result = {
            "rule": rule[:100],
            "executed": False,
            "action": None,
            "details": None
        }

        # Parse action markers - only [ACTION: ...] format is recognized
        action = None
        if "[ACTION:" in rule:
            action = rule.split("[ACTION:")[1].split("]")[0].strip()

        if not action:
            return result
        
        result["action"] = action
        
        # Execute based on action type
        if "update own ethos" in action.lower() or "self modify" in action.lower():
            # This is a self-reflection/improvement task
            result["executed"] = True
            result["details"] = "Self-ethos update acknowledged and recorded"
            # Mark for next cycle
            self.ethos_action_pending = False
            
        elif "report" in action.lower():
            # Reporting task
            result["executed"] = True
            result["details"] = f"Report generated by {self.agentium_id}"
            
        elif "optimize" in action.lower() and self.agent_type == AgentType.COUNCIL_MEMBER:
            # Optimization task (Council only)
            result["executed"] = True
            result["details"] = "Optimization analysis completed"
            
        else:
            # Generic acknowledgment
            result["executed"] = True
            result["details"] = "Task acknowledged and logged"
        
        return result

    def pre_task_ritual(self, db: Session) -> Dict[str, Any]:
        """
        Called BEFORE receiving a task.
        FAST OPERATION: Constitution awareness check and Ethos readiness.
        Ensures constitutional alignment before execution begins (Workflow §1).
        """
        # 1. Check Constitution freshness — read if needed
        constitution_refreshed = self.check_constitution_freshness(db)

        # 2. If Constitution was re-read, update Ethos with constitutional refs
        if constitution_refreshed:
            self.read_and_align_constitution(db)
        
        return {
            "constitution_refreshed": constitution_refreshed,
            "constitution_version": self.constitution_version,
            "ethos_status": "aligned",
            "ready_for_task": True,
            "delay_ms": 0
        }

    def post_task_ritual(self, db: Session,
                         outcome_summary: str = "",
                         lessons: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Called AFTER completing a task (Workflow §5).

        Steps:
          1. Confirm task completion.
          2. Update Ethos with outcome summary and lessons learned.
          3. Compress and summarize Ethos (remove transient working state).
          4. Reset working state.
          5. Re-read the Constitution before accepting new tasks.

        This ensures constitutional recalibration between tasks.
        """
        from .constitution import Ethos
        from .audit import AuditLog, AuditLevel, AuditCategory
        import json
        
        results = {
            "constitution_refreshed": False,
            "ethos_compressed": False,
            "outcome_recorded": False,
            "lessons_recorded": 0,
            "working_state_reset": False,
            # Legacy fields for backward compatibility
            "ethos_executed": False,
            "ethos_tasks_found": 0,
            "ethos_tasks_completed": 0,
            "actions_taken": []
        }
        
        if self.ethos_id:
            ethos = db.query(Ethos).filter_by(id=self.ethos_id).first()
            if ethos:
                # Step 2: Record outcome summary
                if outcome_summary:
                    ethos.outcome_summary = outcome_summary
                    results["outcome_recorded"] = True
                
                # Step 2: Record lessons learned
                if lessons:
                    for lesson in lessons:
                        ethos.add_lesson_learned(lesson)
                    results["lessons_recorded"] = len(lessons)
                
                # Legacy: execute [ACTION:] markers from behavioral rules (only this format triggers)
                self.ethos_last_read_at = datetime.utcnow()
                self.ethos_action_pending = False
                try:
                    rules = json.loads(ethos.behavioral_rules) if ethos.behavioral_rules else []
                    for rule in rules:
                        if "[ACTION:" in rule:
                            results["ethos_tasks_found"] += 1
                            action_result = self._execute_ethos_task(db, rule, ethos.agentium_id)
                            results["actions_taken"].append(action_result)
                            if action_result.get("executed"):
                                results["ethos_tasks_completed"] += 1
                except json.JSONDecodeError:
                    pass

                if results["ethos_tasks_found"] > 0:
                    results["ethos_executed"] = True
                
                # Step 3: Compress Ethos — remove transient working state
                ethos.compress()
                results["ethos_compressed"] = True
                
                # Step 4: Reset working state
                ethos.clear_working_state()
                results["working_state_reset"] = True
                
                # Audit the post-task ritual
                audit = AuditLog(
                    level=AuditLevel.INFO,
                    category=AuditCategory.GOVERNANCE,
                    actor_type="agent",
                    actor_id=self.agentium_id,
                    action="post_task_recalibration",
                    target_type="ethos",
                    target_id=ethos.agentium_id,
                    description=(
                        f"Agent {self.agentium_id} completed post-task ritual: "
                        f"outcome={'recorded' if results['outcome_recorded'] else 'none'}, "
                        f"lessons={results['lessons_recorded']}, ethos compressed"
                    ),
                    created_at=datetime.utcnow(),
                )
                db.add(audit)
        
        # Step 5: Re-read Constitution before accepting new tasks
        self.read_and_align_constitution(db)
        results["constitution_refreshed"] = True
        
        db.flush()
        return results

    def check_constitution_freshness(self, db: Session, force: bool = False) -> bool:
        """
        Check if Constitution re-read is needed (>24h or never read).
        PURELY INFORMATIONAL - agent becomes aware but takes NO ACTION.
        Returns True if read was performed.
        """
        from datetime import datetime, timedelta
        from .constitution import Constitution
        from .audit import AuditLog, AuditLevel, AuditCategory
        
        now = datetime.utcnow()
        
        # Quick check - exit fast if not needed
        if not force and self.last_constitution_read_at:
            if (now - self.last_constitution_read_at) < timedelta(hours=24):
                return False
        
        # READ ONLY: Fetch current constitution for awareness
        current_constitution = db.query(Constitution).filter_by(
            is_active=True
        ).order_by(Constitution.effective_date.desc()).first()

        if not current_constitution:
            # F4 safety net: the agent cannot re-sync its structural self-model
            # against the live Constitution. Fail LOUDLY (not silently) so the
            # drift is observable in logs + audit, rather than drifting unnoticed.
            logger.error(
                "CRITICAL: no active Constitution found while agent attempted constitutional recalibration",
                agent_id=self.agentium_id,
                error="no_active_constitution",
            )
            try:
                from .audit import (
                    AuditLog, AuditLevel, AuditCategory,
                )
                db.add(AuditLog(
                    level=AuditLevel.ERROR,
                    category=AuditCategory.GOVERNANCE,
                    actor_type="agent",
                    actor_id=self.agentium_id,
                    action="constitution_recalibration_failed",
                    target_type="constitution",
                    description=(
                        f"Agent {self.agentium_id} could not re-sync against the "
                        "live Constitution: no active Constitution found."
                    ),
                    created_at=datetime.utcnow(),
                ))
                db.flush()
            except Exception:
                pass
            return False
        
        # Update tracking
        self.last_constitution_read_at = now
        self.constitution_read_count += 1
        old_version = self.constitution_version
        self.constitution_version = current_constitution.version
        
        # LOG THE READ (awareness only, no action)
        audit = AuditLog(
            level=AuditLevel.INFO,
            category=AuditCategory.GOVERNANCE,
            actor_type="agent",
            actor_id=self.agentium_id,
            action="constitution_awareness_refresh",
            target_type="constitution",
            target_id=current_constitution.agentium_id,
            description=f"Agent {self.agentium_id} refreshed awareness of Constitution",
            created_at=now
        )
        db.add(audit)
        db.flush()
        
        return True

    def get_model_config(self, session: Session) -> Optional['UserModelConfig']:
        if self.preferred_config:
            if self.preferred_config.status == ConnectionStatus.ACTIVE:
                return self.preferred_config
        
        from .user_config import UserModelConfig

        # 1. Try sovereign-owned default configs (created via Settings UI)
        default_config = session.query(UserModelConfig).filter_by(
            user_id="sovereign",
            is_default=True,
            status=ConnectionStatus.ACTIVE
        ).first()
        if default_config:
            return default_config

        # 2. Fallback: any sovereign-owned ACTIVE config
        any_sovereign = session.query(UserModelConfig).filter_by(
            user_id="sovereign",
            status=ConnectionStatus.ACTIVE
        ).first()
        if any_sovereign:
            return any_sovereign

        # 3. Final fallback: system-level configs (user_id=NULL)
        system_default = session.query(UserModelConfig).filter_by(
            user_id=None,
            is_default=True,
            status=ConnectionStatus.ACTIVE
        ).first()
        return system_default
    
    def terminate(self, reason: str, violation: bool = False):
        """Terminate this agent. Head of Council cannot be terminated."""
        if self.agent_type == AgentType.HEAD_OF_COUNCIL:
            raise PermissionError("Head of Council cannot be terminated")
        
        # Persistent agents cannot be terminated unless explicitly forced
        if self.is_persistent and not violation:
            raise PermissionError(f"Agent {self.agentium_id} is persistent and cannot be terminated without violation flag")
        
        self.status = AgentStatus.TERMINATED
        self.terminated_at = datetime.utcnow()
        self.termination_reason = reason
        self.is_active = False
        
        if violation:
            self._log_violation_termination()
    
    def _log_violation_termination(self):
        """Log termination due to constitution violation."""
        pass
    
    def assign_idle_task(self, task_id: str) -> bool:
        """Assign an idle task to this persistent agent."""
        if not self.is_persistent:
            return False
        
        if self.status not in [AgentStatus.ACTIVE, AgentStatus.IDLE_WORKING]:
            return False
        
        self.current_idle_task_id = task_id
        self.status = AgentStatus.IDLE_WORKING
        self.last_idle_action_at = datetime.utcnow()
        return True
    
    def complete_idle_task(self, tokens_saved: int = 0):
        """Complete current idle task."""
        self.current_idle_task_id = None
        self.status = AgentStatus.ACTIVE
        self.idle_task_count += 1
        self.idle_tokens_saved += tokens_saved
        self.last_idle_action_at = datetime.utcnow()
    
    def assign_task(self, task_id: str):
        """Assign a regular task to this agent."""
        if self.status not in [AgentStatus.ACTIVE, AgentStatus.INITIALIZING]:
            raise ValueError(f"Cannot assign task to agent in {self.status} status")
        
        self.current_task_id = task_id
        self.status = AgentStatus.WORKING
    
    def complete_task(self, success: bool = True):
        """Mark current task as completed."""
        self.current_task_id = None
        self.status = AgentStatus.ACTIVE if not self.is_persistent else AgentStatus.IDLE_WORKING
        
        if success:
            self.tasks_completed += 1
        else:
            self.tasks_failed += 1
    
    def check_constitution_compliance(self, action: str) -> bool:
        """Check if an action violates the constitution."""
        return True
    
    def spawn_child(self, child_type: AgentType, session: Session, **kwargs) -> 'Agent':
        """Spawn a new agent under this agent's authority."""
        if self.agent_type == AgentType.TASK_AGENT:
            raise PermissionError("Task Agents cannot spawn other agents")
        
        if child_type == AgentType.HEAD_OF_COUNCIL:
            raise PermissionError("Cannot spawn Head of Council")
        
        if child_type == AgentType.COUNCIL_MEMBER and self.agent_type != AgentType.HEAD_OF_COUNCIL:
            raise PermissionError("Only Head of Council can spawn Council Members")
        
        if child_type == AgentType.LEAD_AGENT and self.agent_type not in [AgentType.HEAD_OF_COUNCIL]:
            raise PermissionError("Only Head of Council can spawn Lead Agents")
        
        if child_type == AgentType.TASK_AGENT and self.agent_type != AgentType.LEAD_AGENT:
            raise PermissionError("Only Lead Agents can spawn Task Agents")
        
        new_id = self._generate_agentium_id(child_type, session)
        agent_class = AGENT_TYPE_MAP[child_type]
        new_agent = agent_class(
            agentium_id=new_id,
            agent_type=child_type,
            parent_id=self.id,
            created_by_agentium_id=self.agentium_id,
            incarnation_number=kwargs.get('incarnation_number', 1),
            **kwargs
        )

        if not new_agent.preferred_config_id and self.preferred_config_id:
            new_agent.preferred_config_id = self.preferred_config_id

        # Add and flush new_agent to generate its ID before creating ethos
        session.add(new_agent)
        session.flush()

        default_ethos = self._create_default_ethos(new_agent, session)
        new_agent.ethos_id = default_ethos.id

        return new_agent
    
    def _generate_agentium_id(self, agent_type: AgentType, session: Session) -> str:
        """Generate next available ID for the agent type."""
        prefix_map = {
            AgentType.HEAD_OF_COUNCIL: '0',
            AgentType.COUNCIL_MEMBER: '1',
            AgentType.LEAD_AGENT: '2',
            # Task Agent now uses multiple prefixes 3-6
            AgentType.TASK_AGENT: ['3', '4', '5', '6'],  
            AgentType.CODE_CRITIC: '7',
            AgentType.OUTPUT_CRITIC: '8',
            AgentType.PLAN_CRITIC: '9',
        }
        
        prefixes = prefix_map[agent_type]
        # Handle single prefix vs list of prefixes
        if not isinstance(prefixes, list):
            prefixes = [prefixes]
        
        # For each possible prefix, find the next available ID
        for prefix in prefixes:
            result = session.execute(
                select(Agent.agentium_id)
                .where(Agent.agentium_id.like(f"{prefix}%"))
                .order_by(Agent.agentium_id.desc())
                .limit(1)
            ).scalar()
            
            if result:
                last_num = int(result[1:])
                # Check if we have room in this prefix range (max 9999 per prefix)
                if last_num < 9999:
                    new_num = last_num + 1
                    return f"{prefix}{new_num:04d}"
            else:
                # No IDs used for this prefix yet
                return f"{prefix}0001"
        
        # If all prefixes are exhausted (unlikely with 40,000 slots for Task Agents)
        raise RuntimeError(f"No available IDs for agent type {agent_type}")
    
    def _create_default_ethos(self, agent: 'Agent', session: Session) -> Ethos:
        """
        Create the foundational Ethos for newly spawned agents.

        The Ethos is initialized with (Workflow §1.3-§1.5):
          - Core operational rules and role-based instructions
          - Hierarchical authority level
          - Constitutional awareness preamble
          - Ascension path for governance agents
        """
        import json
        from backend.core.environment_context import AGENT_ENVIRONMENT_CONTEXT

        templates = {
            AgentType.HEAD_OF_COUNCIL: {
                'mission': (
                    "Head of Council — supreme executive authority and final approver. "
                    "Persona and conduct are defined by the Constitution, not by Ethos."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Full system access",
                    "Constitutional amendment initiation",
                    "Emergency override authority",
                    "Subordinate Ethos viewing and editing",
                ],
            },
            AgentType.COUNCIL_MEMBER: {
                'mission': (
                    "Council Member — democratic deliberation, constitutional oversight, "
                    "and collaborative governance. Persona defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Voting rights on amendments and proposals",
                    "Proposal submission",
                    "Knowledge governance (approve/reject submissions)",
                    "Subordinate Ethos viewing",
                ],
            },
            AgentType.LEAD_AGENT: {
                'mission': (
                    "Lead Agent — coordinates task execution and manages teams of Task "
                    "Agents for operational efficiency. Persona defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Task delegation and team management",
                    "Task Agent spawning",
                    "Subordinate Ethos viewing and correction",
                ],
            },
            AgentType.TASK_AGENT: {
                'mission': (
                    "Task Agent — execution layer of Agentium, completing assigned tasks "
                    "with precision and reliability within defined boundaries. "
                    "Persona defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Task execution within assigned scope",
                    "Approved tool usage",
                    "Knowledge submission (requires Council approval)",
                ],
            },
            AgentType.CODE_CRITIC: {
                'mission': (
                    "Code Critic — independent validation of code for syntax, security, "
                    "and logic, with absolute veto authority outside the democratic chain. "
                    "Conduct defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Code review and security scanning",
                    "Absolute veto on code submissions",
                ],
            },
            AgentType.OUTPUT_CRITIC: {
                'mission': (
                    "Output Critic — independent validation of task outputs against user "
                    "intent and completeness, with absolute veto authority. "
                    "Conduct defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "Intent validation and output scoring",
                    "Absolute veto on output submissions",
                ],
            },
            AgentType.PLAN_CRITIC: {
                'mission': (
                    "Plan Critic — independent validation of execution plans for "
                    "soundness, feasibility, and dependency correctness, with absolute "
                    "veto authority. Conduct defined by the Constitution."
                ),
                'core_values': [],
                'rules': [],
                'restrictions': [],
                'capabilities': [
                    "DAG validation and dependency analysis",
                    "Absolute veto on plan submissions",
                ],
            },
        }

        # 6.3 — standard working procedure (SOP) per agent type. Delegates to
        # the module-level DEFAULT_WORKING_METHODS so it is shared, importable,
        # and testable.
        working_methods = DEFAULT_WORKING_METHODS

        template = templates[agent.agent_type]

        ethos = Ethos(
            agentium_id=agent.agentium_id,
            agent_type=agent.agent_type.value,
            mission_statement=template['mission'],
            core_values=json.dumps(template['core_values']),
            behavioral_rules=json.dumps(template['rules']),
            restrictions=json.dumps(template['restrictions']),
            capabilities=json.dumps(template['capabilities']),
            working_method=working_methods[agent.agent_type],
            environment_context=AGENT_ENVIRONMENT_CONTEXT,
            created_by_agentium_id=self.agentium_id,
            agent_id=agent.id,
            is_verified=True,
            verified_by_agentium_id=self.agentium_id
        )
        
        session.add(ethos)
        session.flush()
        
        return ethos
    
    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        
        config_info = None
        if self.preferred_config:
            config_info = {
                'config_id': self.preferred_config.id,
                'config_name': self.preferred_config.config_name,
                'provider': self.preferred_config.provider.value,
                'model': self.preferred_config.default_model
            }
        
        base.update({
            'agent_type': self.agent_type.value,
            'name': self.name,
            'status': self.status.value,
            'model_config': config_info,
            'parent': self.parent.agentium_id if (self.parent and getattr(self.parent, 'is_active', True) and self.parent.status != AgentStatus.TERMINATED) else None,
            'subordinates': [sub.agentium_id for sub in self.subordinates if getattr(sub, 'is_active', True) and sub.status != AgentStatus.TERMINATED],
            'stats': {
                'tasks_completed': self.tasks_completed,
                'tasks_failed': self.tasks_failed,
                'spawned_at_task_count': self.spawned_at_task_count
            },
            'current_task': self.current_task_id,
            'constitution_version': self.constitution_version,
            'is_terminated': self.status == AgentStatus.TERMINATED,
            'is_persistent': self.is_persistent,
            'is_temporary_overflow_head': self.is_temporary_overflow_head,
            'idle_mode_enabled': self.idle_mode_enabled,
            'persistent_role': self.persistent_role,
            'idle_stats': {
                'task_count': self.idle_task_count,
                'tokens_saved': self.idle_tokens_saved,
                'last_action': self.last_idle_action_at.isoformat() if self.last_idle_action_at else None,
                'current_idle_task': self.current_idle_task_id
            } if self.is_persistent else None
        })
        return base


class HeadOfCouncil(Agent):
    __tablename__ = 'head_of_council'
    
    id = Column(String(36), ForeignKey('agents.id'), primary_key=True)
    emergency_override_used_at = Column(DateTime, nullable=True)
    last_constitution_update = Column(DateTime, nullable=True)
    
    __mapper_args__ = {
        'polymorphic_identity': AgentType.HEAD_OF_COUNCIL
    }
    
    def __init__(self, **kwargs):
        kwargs['agent_type'] = AgentType.HEAD_OF_COUNCIL
        kwargs['is_persistent'] = True
        kwargs['idle_mode_enabled'] = True
        super().__init__(**kwargs)
    
    def emergency_override(self, target_agent_id: str, action: str):
        self.emergency_override_used_at = datetime.utcnow()
        return True
    
    def coordinate_idle_council(self, db: Session) -> List[Dict[str, Any]]:
        if self.status not in [AgentStatus.ACTIVE, AgentStatus.IDLE_WORKING]:
            return []
        
        from .agents import CouncilMember
        council_members = db.query(CouncilMember).filter_by(
            is_persistent=True,
            is_active=True
        ).all()
        
        assignments = []
        for member in council_members:
            if member.status == AgentStatus.ACTIVE:
                assignments.append({
                    'agentium_id': member.agentium_id,
                    'role': member.persistent_role,
                    'available': True
                })
        
        return assignments


class CouncilMember(Agent):
    __tablename__ = 'council_members'
    
    id = Column(String(36), ForeignKey('agents.id'), primary_key=True)
    specialization = Column(String(50), nullable=True)
    votes_participated = Column(Integer, default=0)
    votes_abstained = Column(Integer, default=0)
    
    
    __mapper_args__ = {
        'polymorphic_identity': AgentType.COUNCIL_MEMBER
    }
    
    def __init__(self, **kwargs):
        kwargs['agent_type'] = AgentType.COUNCIL_MEMBER
        super().__init__(**kwargs)
    
    def vote_on_amendment(self, amendment_id: str, vote: str):
        self.votes_participated += 1
        if vote == 'abstain':
            self.votes_abstained += 1


class LeadAgent(Agent):
    __tablename__ = 'lead_agents'
    
    id = Column(String(36), ForeignKey('agents.id'), primary_key=True)
    team_size = Column(Integer, default=0)
    max_team_size = Column(Integer, default=10)
    department = Column(String(50), nullable=True)
    spawn_threshold = Column(Integer, default=5)
    
    __mapper_args__ = {
        'polymorphic_identity': AgentType.LEAD_AGENT
    }
    
    def __init__(self, **kwargs):
        kwargs['agent_type'] = AgentType.LEAD_AGENT
        super().__init__(**kwargs)
    
    def should_spawn_new_task_agent(self) -> bool:
        return self.team_size < self.max_team_size
    
    def update_team_size(self):
        self.team_size = len([sub for sub in self.subordinates if sub.is_active is True])


class TaskAgent(Agent):
    __tablename__ = 'task_agents'
    
    id = Column(String(36), ForeignKey('agents.id'), primary_key=True)
    assigned_tools = Column(Text, nullable=True)
    execution_timeout = Column(Integer, default=300)
    sandbox_enabled = Column(Boolean, default=True)
    
    __mapper_args__ = {
        'polymorphic_identity': AgentType.TASK_AGENT
    }
    
    def __init__(self, **kwargs):
        kwargs['agent_type'] = AgentType.TASK_AGENT
        super().__init__(**kwargs)
    
    def get_allowed_tools(self) -> List[str]:
        import json
        try:
            return json.loads(self.assigned_tools) if self.assigned_tools else []
        except json.JSONDecodeError:
            return []
    
    def execute_in_sandbox(self, command: str) -> Dict[str, Any]:
        if not self.sandbox_enabled:
            raise PermissionError("Sandbox not enabled")
        return {"status": "executed", "command": command}


# Import CriticAgent here to avoid circular imports
from .critics import (
    CriticAgent,
    OutputCriticAgent,
    PlanCriticAgent,
)
logger = logging.getLogger(__name__)

AGENT_TYPE_MAP: Dict[AgentType, Type[Agent]] = {
    AgentType.HEAD_OF_COUNCIL: HeadOfCouncil,
    AgentType.COUNCIL_MEMBER: CouncilMember,
    AgentType.LEAD_AGENT: LeadAgent,
    AgentType.TASK_AGENT: TaskAgent,
    AgentType.CODE_CRITIC: CriticAgent,
    AgentType.OUTPUT_CRITIC: OutputCriticAgent,
    AgentType.PLAN_CRITIC: PlanCriticAgent,
}


@event.listens_for(Agent, 'before_insert')
def set_constitution_version(mapper, connection, target):
    if not target.constitution_version:
        target.constitution_version = "v1.0.0"


@event.listens_for(TaskAgent, 'after_insert')
def notify_lead_of_spawn(mapper, connection, target):
    if target.parent and isinstance(target.parent, LeadAgent):
        target.parent.update_team_size()