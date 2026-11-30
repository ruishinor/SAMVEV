"""Builders: interim data -> web/data/*.json, in dependency order."""
BUILDERS = []


def assert_population_build_allowed(names, world):
    """Never silently overwrite a migrated population with legacy world/region/lens builders."""
    if "population" in names and list(names)!=["population"]:
        raise ValueError("population must run alone as a guarded fixed-frame rebuild")
    if "population_spatial" in world and (not names or set(names)&{"world","regions","lenses"}):
        raise ValueError("migrated population: legacy world/regions/lenses rebuild disabled; use build population or an explicit coordinated geography migration")


def run(names):
    import importlib
    from ..core.paths import WEB_DATA
    from ..core.store import read_json
    path=WEB_DATA/"world.json"
    assert_population_build_allowed(names,read_json(path) if path.exists() else {})
    if list(names)==["population"]:
        from . import population
        population.build()
        return
    order = ["world", "regions", "munis", "relief", "resources", "infrastructure", "wonders", "shelters", "uplinks", "climate", "nve_environment", "commuting", "nordic_commuting", "transport", "lenses", "catalog", "version"]
    for name in order:
        if names and name not in names:
            continue
        try:
            mod = importlib.import_module(f"pipeline.build.{name}")
        except ModuleNotFoundError as e:
            if e.name == f"pipeline.build.{name}":
                print(f"build {name}: (not implemented)")
                continue
            raise
        import time
        t0 = time.time()
        mod.build()
        print(f"build {name:14s} ok ({time.time()-t0:.1f}s)")
