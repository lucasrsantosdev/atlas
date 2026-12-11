import pytest

from atlas.robotics.cognition.execution_loop import CognitiveExecutionLoop
from atlas.robotics.cognition.hierarchical_planner import (
    HierarchicalPlanner, Task
)
from atlas.embodiment.dialogue import DialogueCoordinator


def make_loop(*actions, **kwargs):
    planner = HierarchicalPlanner(
        {"goal": Task("goal", tuple(Task(a) for a in actions))},
        {"nod", "neutral", "look"},
    )

    return CognitiveExecutionLoop(planner, **kwargs)


def test_repeated_failed_action_not_marked_completed():
    loop = make_loop("nod", "nod", max_replans=0)
    calls = []

    def execute(action):
        calls.append(action)
        return len(calls) == 1

    result = loop.run(
        "goal",
        session="test",
        execute=execute,
        fallback={"nod": ("neutral",)},
    )

    assert result.status == "failed"
    assert result.completed == ("nod",)
    assert result.attempted == ("nod", "nod")


def test_invalid_fallback_rejected_before_execution():
    loop = make_loop("look", "nod")
    calls = []

    with pytest.raises(ValueError):
        loop.run(
            "goal",
            session="test",
            execute=lambda action: calls.append(action),
            fallback={"nod": ("unapproved",)},
        )

    assert calls == []


def test_duplicate_fallback_rejected():
    loop = make_loop("nod")

    with pytest.raises(ValueError):
        loop.run(
            "goal",
            session="test",
            execute=lambda action: True,
            fallback={"nod": ("nod",)},
        )


def test_permission_denial_blocks_fallback():
    loop = make_loop("nod")
    calls = []

    def execute(action):
        calls.append(action)
        raise PermissionError("denied")

    result = loop.run(
        "goal",
        session="test",
        execute=execute,
        fallback={"nod": ("neutral",)},
    )

    assert result.status == "blocked"
    assert calls == ["nod"]


def test_nonboolean_observation_blocks_execution():
    loop = make_loop("nod")
    calls = []

    result = loop.run(
        "goal",
        session="test",
        execute=lambda action: calls.append(action),
        observe=lambda: "unsafe",
    )

    assert result.status == "blocked"
    assert calls == []


class FakeMemory:
    def __init__(self):
        self.reads = 0
        self.writes = 0

    def recall(self, text):
        self.reads += 1
        return "memory"

    def remember(self, text, answer):
        self.writes += 1


class FakeResponder:
    def reply(self, text, history):
        return "Atlas"


def test_dialogue_memory_disabled_by_default():
    memory = FakeMemory()
    dialogue = DialogueCoordinator(FakeResponder(), memory)

    assert dialogue.reply("hello", []) == "Atlas"
    assert memory.reads == 0
    assert memory.writes == 0


def test_dialogue_memory_explicit_authorization():
    memory = FakeMemory()
    dialogue = DialogueCoordinator(FakeResponder(), memory)

    dialogue.reply("hello", [], memory_authorized=True)

    assert memory.reads == 1
    assert memory.writes == 1


def test_dialogue_rejects_invalid_authorization():
    memory = FakeMemory()
    dialogue = DialogueCoordinator(FakeResponder(), memory)

    with pytest.raises(TypeError):
        dialogue.reply("hello", [], memory_authorized="yes")

    assert memory.reads == 0
    assert memory.writes == 0
