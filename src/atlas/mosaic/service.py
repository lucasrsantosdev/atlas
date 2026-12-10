"""Mosaic v0.1 analysis pipeline: interpretation only, never execution."""
from __future__ import annotations
from collections.abc import Iterable
import re
from atlas.mosaic.context import select_context
from atlas.mosaic.entities import extract_entities
from atlas.mosaic.intent import classify_intent, normalize
from atlas.mosaic.models import ContextItem, IntentType, MosaicRequest, MosaicResult
from atlas.mosaic.task_classifier import classify_domain, is_task, required_capabilities
from atlas.mosaic.planning import ExecutionPlan, PlanRisk, PlanStep

class MosaicService:
    """Analyze user requests without executing tools or persisting memory."""

    def __init__(self, available_context: Iterable[ContextItem] = ()) -> None:
        self._available_context = tuple(available_context)

    def analyze(self, request: MosaicRequest) -> MosaicResult:
        if not isinstance(request, MosaicRequest):
            raise TypeError("request must be a MosaicRequest")
        text = request.user_input
        if not isinstance(text, str):
            raise TypeError("user_input must be a string")
        intent = classify_intent(text)
        domain = classify_domain(text)
        requires_context = intent in {IntentType.QUESTION, IntentType.RETRIEVAL, IntentType.TASK}
        selected = select_context(text, self._available_context) if requires_context else ()
        return MosaicResult(
            intent=intent,
            domain=domain,
            is_task=is_task(intent),
            requires_context=requires_context,
            entities=extract_entities(text),
            required_capabilities=required_capabilities(text, intent, domain),
            context=selected,
            memory_candidates=(),
        )

    def plan(self, request: MosaicRequest) -> ExecutionPlan:
        """Produce an advisory plan, never execute or authorize actions."""

        analysis = self.analyze(request)
        goal = request.user_input.strip()

        if not goal:
            raise ValueError("Planning requires a non-empty goal")

        normalized = normalize(goal)

        write_hint = bool(re.search(
            r"\b(salve|escreva|delete|apague|commit|push|write|"
            r"remova|exclua|instale|merge|reset|rebase|checkout|"
            r"restore|clean|delete|shutdown)\b",
            normalized,
        ))

        requires_review = (
            write_hint
            or analysis.intent in {
                IntentType.COMMAND,
                IntentType.TASK,
                IntentType.MEMORY_REQUEST,
            }
        )

        steps = []
        needs_context = analysis.requires_context

        if needs_context:
            steps.extend([
                PlanStep(
                    "retrieve",
                    "memory.read",
                    "Request authorized relevant memories",
                ),
                PlanStep(
                    "retrieve",
                    "knowledge.read",
                    "Request authorized relevant knowledge",
                ),
            ])

        if re.search(r"\bgit\b", normalized):

            git_read_hint = bool(re.search(
                r"\bgit\s+(status|log|diff|show)\b",
                normalized,
            ))

            if write_hint:
                steps.append(PlanStep(
                    "tool",
                    "git.write",
                    "Propose Git action for authorization",
                ))
                requires_review = True

            elif git_read_hint:
                steps.append(PlanStep(
                    "tool",
                    "git.read",
                    "Propose Git inspection for authorization",
                ))

            else:
                steps.append(PlanStep(
                    "review",
                    "git.review",
                    "Review unspecified Git operation",
                ))
                requires_review = True

        steps.append(PlanStep(
            "model",
            "reasoning",
            "Generate grounded response",
        ))

        risk = PlanRisk.HIGH if requires_review else PlanRisk.LOW

        if len(goal) > 500 or len(steps) > 3:
            complexity = "high"
        elif len(steps) > 1:
            complexity = "medium"
        else:
            complexity = "low"

        return ExecutionPlan(
            goal=goal,
            complexity=complexity,
            risk=risk,
            needs_memory=needs_context,
            needs_knowledge=needs_context,
            capabilities=tuple(
                capability.value
                for capability in analysis.required_capabilities
            ),
            steps=tuple(steps),
        )
