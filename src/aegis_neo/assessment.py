from dataclasses import dataclass, field
from typing import Literal


ValueType = Literal["observation", "assumption", "derived"]


@dataclass
class ValueRange:
    minimum: float
    maximum: float


@dataclass
class AssessmentValue:
    name: str
    value: float | ValueRange
    unit: str
    value_type: ValueType
    source: str
    depends_on: list[str] = field(default_factory=list)


@dataclass
class Assessment:
    values: dict[str, AssessmentValue] = field(default_factory=dict)

    def add(self, value: AssessmentValue) -> None:
        self.values[value.name] = value

    def get(self, name: str) -> AssessmentValue:
        return self.values[name]

    def validate_structure(self) -> list[str]:
        errors = []

        for value in self.values.values():
            if isinstance(value.value, ValueRange):
                if value.value.minimum > value.value.maximum:
                    errors.append(
                        f"{value.name} has invalid range: "
                        f"minimum {value.value.minimum} > "
                        f"maximum {value.value.maximum}"
                    )

            if value.value_type == "derived" and not value.depends_on:
                errors.append(
                    f"{value.name} is derived but has no dependencies"
                )

            if value.value_type in ("observation", "assumption") and value.depends_on:
                errors.append(
                    f"{value.name} is {value.value_type} but has dependencies"
                )

        return errors

    def validate_dependencies(self) -> list[str]:
        errors = []

        for value in self.values.values():
            for dependency in value.depends_on:
                if dependency not in self.values:
                    errors.append(
                        f"{value.name} depends on missing value: {dependency}"
                    )

        return errors
