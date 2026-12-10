import pytest

from atlas.mosaic import (
    ContextItem,
    ExecutionPlan,
    IntentType,
    MosaicRequest,
    MosaicService,
    PlanRisk,
)


def test_conversation_plan():
    plan = MosaicService().plan(MosaicRequest("Ola"))

    assert isinstance(plan, ExecutionPlan)
    assert plan.risk == PlanRisk.LOW
    assert not plan.needs_memory
    assert not plan.needs_knowledge
    assert len(plan.steps) == 1


def test_retrieval_plan():
    plan = MosaicService().plan(
        MosaicRequest("Procure nos documentos do Atlas")
    )

    assert plan.needs_memory
    assert plan.needs_knowledge
    assert {s.capability for s in plan.steps} >= {
        "memory.read",
        "knowledge.read",
    }


def test_command_requires_review():
    plan = MosaicService().plan(
        MosaicRequest("Execute o script Python")
    )

    assert plan.risk == PlanRisk.HIGH


def test_task_requires_review():
    plan = MosaicService().plan(
        MosaicRequest("Crie um codigo Python")
    )

    assert plan.risk == PlanRisk.HIGH


def test_git_read_hint():
    plan = MosaicService().plan(
        MosaicRequest("Qual o resultado de git status?")
    )

    assert "git.read" in {
        step.capability for step in plan.steps
    }


def test_git_write_hint():
    plan = MosaicService().plan(
        MosaicRequest("Execute git push")
    )

    assert plan.risk == PlanRisk.HIGH
    assert "git.write" in {
        step.capability for step in plan.steps
    }


def test_unspecified_git_requires_review():
    plan = MosaicService().plan(
        MosaicRequest("Use git")
    )

    assert plan.risk == PlanRisk.HIGH
    assert any(
        step.capability == "git.review"
        for step in plan.steps
    )


def test_memory_request_does_not_execute():
    service = MosaicService()
    request = MosaicRequest("Nao memorize esta informacao")
    analysis = service.analyze(request)
    plan = service.plan(request)

    assert analysis.intent == IntentType.MEMORY_REQUEST
    assert analysis.memory_candidates == ()
    assert plan.risk == PlanRisk.HIGH
    assert not plan.needs_memory


def test_preserve_analysis_context_and_entities():
    service = MosaicService((
        ContextItem("Atlas Python", "local", 1.0),
    ))

    request = MosaicRequest("Explique Python no Atlas")
    before = service.analyze(request)

    plan = service.plan(request)

    assert before.context
    assert before.entities
    assert service.analyze(request) == before
    assert plan.max_steps == 8
    assert plan.max_retries == 2
    assert len(plan.steps) <= plan.max_steps


def test_blank_goal_rejected():
    with pytest.raises(ValueError):
        MosaicService().plan(MosaicRequest("   "))
