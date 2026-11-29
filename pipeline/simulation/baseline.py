"""Read the observed exports needed by the simulation."""

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from .codec import SimulationError, canonical_bytes, read_json, sha256

DATASET_ID = "nordicciv/world+cities/v1"


@dataclass(frozen=True, slots=True)
class ContentRef:
    id: str
    sha256: str


@dataclass(frozen=True, slots=True)
class Municipality:
    id: str
    cell: int
    population: int | None


@dataclass(frozen=True, slots=True)
class ObservedBaseline:
    ref: ContentRef
    municipalities: Mapping[str, Municipality]

    def __post_init__(self):
        object.__setattr__(self, "municipalities", MappingProxyType(dict(self.municipalities)))

    @classmethod
    def load(cls, data_dir: Path):
        contents = {name: (data_dir / name).read_bytes() for name in ("world.json", "cities.json")}
        hashes = {name: sha256(raw) for name, raw in contents.items()}
        ref = ContentRef(DATASET_ID, sha256(canonical_bytes(hashes)))
        world = read_json(contents["world.json"])
        cities = read_json(contents["cities.json"])
        try:
            municipalities = _read_municipalities(world, cities)
        except (KeyError, TypeError) as exc:
            raise SimulationError("Invalid fields in world.json or cities.json") from exc
        return cls(ref, municipalities)

    def municipality(self, identifier: str) -> Municipality:
        try:
            return self.municipalities[identifier]
        except KeyError:
            raise SimulationError(f"Unknown municipality ID: {identifier}") from None


def _read_municipalities(world, cities):
    grid = world["grid"]
    cols, rows = grid["cols"], grid["rows"]
    if any(type(dimension) is not int or dimension < 1 for dimension in (cols, rows)):
        raise SimulationError("Invalid baseline grid dimensions")
    size = cols * rows
    owners = world["owner"]
    if type(owners) is not list or len(owners) != size:
        raise SimulationError("Invalid baseline grid size")
    geoids = {row["geoid"] for row in world["counties"]}
    if len(geoids) != len(world["counties"]):
        raise SimulationError("Duplicate municipality ID in world.json")
    municipalities = {}
    for row in cities:
        identifier, cell, population = row["id"], row["cell"], row["population"]
        if type(identifier) is not str or identifier not in geoids or identifier in municipalities:
            raise SimulationError(f"Invalid or duplicate municipality ID in cities.json: {identifier!r}")
        if type(cell) is not int or not 0 <= cell < size or type(owners[cell]) is not int or owners[cell] < 0:
            raise SimulationError(f"Invalid municipality cell for {identifier}")
        if population is not None and (type(population) is not int or population < 0):
            raise SimulationError(f"Invalid municipality population for {identifier}")
        municipalities[identifier] = Municipality(identifier, cell, population)
    if municipalities.keys() != geoids:
        raise SimulationError("Municipality IDs differ between world.json and cities.json")
    return municipalities
