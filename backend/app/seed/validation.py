"""Validate curriculum data before it touches the database."""
import ast
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field, model_validator

_IDENT = r"^[A-Za-z_][A-Za-z0-9_]*$"


class StdoutCase(BaseModel):
    kind: Literal["stdout"]
    stdin: str = ""
    expected_stdout: str
    hidden: bool = False
    label: str = Field(min_length=1, max_length=100)


class CallCase(BaseModel):
    kind: Literal["call"]
    function: str = Field(pattern=_IDENT)
    args: list[Any] = Field(default_factory=list)
    expected: Any
    hidden: bool = False
    label: str = Field(min_length=1, max_length=100)


TestCase = Annotated[Union[StdoutCase, CallCase], Field(discriminator="kind")]


class ModuleSeed(BaseModel):
    sequence_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    difficulty: int = Field(ge=1, le=5)


class ConceptSeed(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)
    module: int
    description: str = ""
    prerequisites: list[str] = Field(default_factory=list)


class ExampleSeed(BaseModel):
    input: str
    output: str


class ExerciseSeed(BaseModel):
    slug: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=80)
    module: int
    concept: str
    position: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    difficulty: int = Field(ge=1, le=5)
    description: str = Field(min_length=1)
    learning_objectives: list[str] = Field(min_length=1)
    starter_code: str
    examples: list[ExampleSeed] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    expected_behavior: str = ""
    reference_solution: str = Field(min_length=1)
    test_cases: list[TestCase] = Field(min_length=3)
    common_misconceptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check(self) -> "ExerciseSeed":
        trees = {}
        for name in ("starter_code", "reference_solution"):
            try:
                trees[name] = ast.parse(getattr(self, name))
            except SyntaxError as exc:
                raise ValueError(f"{self.slug}: {name} is not valid Python ({exc.msg})") from exc
        if not any(c.hidden for c in self.test_cases):
            raise ValueError(f"{self.slug}: needs at least one hidden test case")
        if all(c.hidden for c in self.test_cases):
            raise ValueError(f"{self.slug}: needs at least one visible test case")
        for case in self.test_cases:
            if case.kind == "call":
                for name, tree in trees.items():
                    defined = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
                    if case.function not in defined:
                        raise ValueError(f"{self.slug}: {name} does not define {case.function}()")
        return self


class CurriculumSeed(BaseModel):
    modules: list[ModuleSeed]
    concepts: list[ConceptSeed]
    exercises: list[ExerciseSeed]

    @model_validator(mode="after")
    def _cross_check(self) -> "CurriculumSeed":
        modules = [m.sequence_number for m in self.modules]
        names = [c.name for c in self.concepts]
        slugs = [e.slug for e in self.exercises]
        for label, values in (("module sequence numbers", modules), ("concept names", names), ("exercise slugs", slugs)):
            if len(values) != len(set(values)):
                raise ValueError(f"duplicate {label}")
        concept_module = {c.name: c.module for c in self.concepts}
        for c in self.concepts:
            if c.module not in modules:
                raise ValueError(f"concept {c.name}: unknown module {c.module}")
            for p in c.prerequisites:
                if p not in concept_module or p == c.name:
                    raise ValueError(f"concept {c.name}: invalid prerequisite {p}")
        positions = set()
        for e in self.exercises:
            if e.module not in modules:
                raise ValueError(f"{e.slug}: unknown module {e.module}")
            if concept_module.get(e.concept) != e.module:
                raise ValueError(f"{e.slug}: concept {e.concept} is not in module {e.module}")
            if (e.module, e.position) in positions:
                raise ValueError(f"{e.slug}: duplicate position {e.position} in module {e.module}")
            positions.add((e.module, e.position))
        return self


def validate_curriculum(raw: dict[str, Any]) -> CurriculumSeed:
    return CurriculumSeed.model_validate(raw)
