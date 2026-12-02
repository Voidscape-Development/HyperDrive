# Checks that every tournament data provider keeps the contract of
# TournamentDataProvider:
# - its public methods take what the base class' take (same parameters, same
#   defaults), so a caller written for one provider works with the others
# - what they return has the shapes of ResultTypes.py (checked against a
#   recorded event in test_startgg_provider.py)
# - when the provider can't be asked, every method raises a ProviderError
#   inside RaiseProviderErrors, and returns something empty outside of it
# Run from the repository root: python test/test_provider_contract.py
import inspect
import os
import sys
import types
from types import UnionType
from typing import Union, get_args, get_origin, get_type_hints, is_typeddict

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("test"))
# Import only the modules needed, not the whole application
for name, path in [
    ("src", "src"),
    ("src.Helpers", "src/Helpers"),
    ("src.TournamentDataProvider", "src/TournamentDataProvider"),
]:
    package = types.ModuleType(name)
    package.__path__ = [os.path.abspath(path)]
    sys.modules[name] = package

import startgg_harness as H

from src.TournamentDataProvider import ResultTypes as R
from src.TournamentDataProvider.ProviderErrors import (
    KIND_TRANSIENT,
    KINDS,
    ProviderError,
    RaiseProviderErrors,
    TransientError,
)
from src.TournamentDataProvider.StartGGDataProvider import StartGGDataProvider
from src.TournamentDataProvider.TournamentDataProvider import TournamentDataProvider

PROVIDERS = [StartGGDataProvider]
NONE = type(None)


def ContractMethods():
    """The base class' own public methods"""
    return sorted(
        name
        for name, value in vars(TournamentDataProvider).items()
        if inspect.isfunction(value) and not name.startswith("_")
    )


def Parameters(function):
    return [
        (p.name, p.kind, p.default)
        for p in inspect.signature(function).parameters.values()
        if p.name != "self"
    ]


# =====================================================
# SIGNATURES
# =====================================================
def TestSignatures():
    methods = ContractMethods()
    assert "GetFutureMatch" in methods and "GetStandings" in methods, methods
    assert "Connect" in methods

    problems = []
    for provider in PROVIDERS:
        for name in methods:
            expected = Parameters(getattr(TournamentDataProvider, name))
            got = Parameters(getattr(provider, name))
            if got != expected:
                problems.append(
                    f"{provider.__name__}.{name}{inspect.signature(getattr(provider, name))}"
                    f" != {inspect.signature(getattr(TournamentDataProvider, name))}"
                )
    assert not problems, "\n" + "\n".join(problems)

    # What a Worker passes is optional everywhere, so a method can be called
    # directly too (the stream queue calls GetFutureMatch(setId))
    for name in methods:
        parameters = inspect.signature(getattr(TournamentDataProvider, name)).parameters
        for extra in ("progress_callback", "cancel_event"):
            if extra in parameters:
                assert parameters[extra].default is None, f"{name}: {extra} has no default"


# =====================================================
# SHAPES
# =====================================================
def Conforms(value, tp, path, missing, types):
    """Where value doesn't have the shape tp (a ResultTypes TypedDict,
    list[...], dict[str, ...], a union or a plain type) says: keys that
    aren't there go to missing, values of another type to types. Keys a
    TypedDict doesn't list are allowed."""
    origin = get_origin(tp)
    if tp is NONE:
        if value is not None:
            types.append(f"{path}: {type(value).__name__}, expected None")
    elif origin in (Union, UnionType):
        for option in get_args(tp):
            foundMissing, foundTypes = [], []
            Conforms(value, option, path, foundMissing, foundTypes)
            if not foundMissing and not foundTypes:
                return
        types.append(f"{path}: {type(value).__name__} matches none of {tp}")
    elif is_typeddict(tp):
        if not isinstance(value, dict):
            types.append(f"{path}: {type(value).__name__}, expected {tp.__name__}")
            return
        for key in sorted(tp.__required_keys__ - value.keys()):
            missing.append(f"{path}: no {key} ({tp.__name__})")
        for key, keyType in get_type_hints(tp).items():
            if key in value:
                Conforms(value[key], keyType, f"{path}.{key}", missing, types)
    elif origin is list:
        if not isinstance(value, list):
            types.append(f"{path}: {type(value).__name__}, expected a list")
            return
        (itemType,) = get_args(tp)
        for i, item in enumerate(value):
            Conforms(item, itemType, f"{path}[]", missing, types)
    elif origin is dict:
        if not isinstance(value, dict):
            types.append(f"{path}: {type(value).__name__}, expected a dict")
            return
        _, valueType = get_args(tp)
        for item in value.values():
            Conforms(item, valueType, f"{path}.*", missing, types)
    elif tp is int and isinstance(value, bool) or not isinstance(value, tp):
        types.append(f"{path}: {type(value).__name__}, expected {tp.__name__}")


def TestChecker():
    """Conforms finds what it should, so passing checks mean something"""
    station = {"id": 1, "identifier": "Main", "type": "stream", "stream": ""}
    for value, tp, expectMissing, expectTypes in [
        (station, R.Station, False, False),
        ({k: v for k, v in station.items() if k != "type"}, R.Station, True, False),
        (dict(station, id="uuid"), R.Station, False, True),
        ([station, None], list[R.Station], False, True),
        ({"1": None}, dict[str, R.Station | None], False, False),
    ]:
        missing, wrong = [], []
        Conforms(value, tp, "case", missing, wrong)
        assert bool(missing) == expectMissing and bool(wrong) == expectTypes, (
            value,
            missing,
            wrong,
        )


# =====================================================
# FAILED IS NOT EMPTY
# =====================================================
# Every method that asks the provider something, how it's called, and what
# it returns when it can't and isn't asked to raise
def Calls(provider, setId, stationId):
    callback = H.Callback()
    return [
        ("GetTournamentData", lambda: provider.GetTournamentData(), {}),
        ("GetTournamentPhases", lambda: provider.GetTournamentPhases(), []),
        ("GetTournamentPhaseGroup", lambda: provider.GetTournamentPhaseGroup("br1"), {}),
        ("GetTournamentPhaseGroupSets", lambda: provider.GetTournamentPhaseGroupSets("br1"), {}),
        ("GetMatch", lambda: provider.GetMatch(setId), None),
        ("GetMatches", lambda: provider.GetMatches(), []),
        ("GetFutureMatch", lambda: provider.GetFutureMatch(setId), {}),
        ("GetStations", lambda: provider.GetStations(), []),
        ("GetStreamQueue", lambda: provider.GetStreamQueue(), {}),
        (
            "GetStreamMatchId",
            lambda: provider.GetStreamMatchId({"id": stationId, "identifier": "Main", "slot": 0}),
            None,
        ),
        ("GetCompletedSets", lambda: provider.GetCompletedSets(), []),
        ("FetchEntrants", lambda: provider.FetchEntrants(), []),
        ("GetStandings", lambda: provider.GetStandings(8), []),
    ], callback


def CheckFailures(name, NewFailing, setId, stationId, kinds):
    """NewFailing(kind): a provider that can't be asked anything, for that
    kind of error"""
    for kind in kinds:
        provider = NewFailing(kind)
        calls, callback = Calls(provider, setId, stationId)
        for method, call, empty in calls:
            # Asked to raise (TournamentDataManager.Run): the kind of error
            try:
                with RaiseProviderErrors():
                    result = call()
            except ProviderError as e:
                assert e.kind == kind, f"{name}.{method}: {e.kind}, expected {kind} ({e})"
            else:
                raise AssertionError(f"{name}.{method} returned {result!r} for a failed request")
            # Called directly (the web server's actions): empty, never raises
            result = call()
            if method == "GetMatch":
                # A set without an id, which the scoreboard ignores
                result = (result or {}).get("id")
            assert not result, f"{name}.{method}: {result!r} for a failed request"
            if empty is not None:
                assert result == empty, f"{name}.{method}: {result!r}, expected {empty!r}"

        # Each set of a queue on its own: None for the ones that failed
        with RaiseProviderErrors():
            assert provider.GetFutureMatchesList([{"id": setId}]) == {"1": None}, name
        # Players' stats emit nothing found, as they did
        with RaiseProviderErrors():
            provider.GetLastSets(playerID="u1", playerNumber="1", callback=callback)
        assert callback.value == {"playerNumber": "1", "last_sets": []}, (name, callback.value)


def TestFailedIsNotEmpty():
    context = H.SetUpApp()

    # start.gg: every request fails
    def FailingStartGG(kind):
        provider = H.NewProvider("https://www.start.gg/tournament/t/event/e", context)

        def query(*args, **kwargs):
            raise ProviderError("made up", kind)

        provider.QueryRequests = query
        return provider

    CheckFailures("start.gg", FailingStartGG, 123, 1, list(KINDS))

    # An answer that isn't one (what a failed request used to look like)
    def NoAnswer(kind):
        provider = H.NewProvider("https://www.start.gg/tournament/t/event/e", context)
        provider.QueryRequests = lambda *args, **kwargs: {}
        return provider

    CheckFailures("start.gg", NoAnswer, 123, 1, [KIND_TRANSIENT])
    assert TransientError("x").kind == KIND_TRANSIENT


if __name__ == "__main__":
    for test in [
        TestSignatures,
        TestChecker,
        TestFailedIsNotEmpty,
    ]:
        test()
        print(f"{test.__name__}: OK")
    print("All provider contract checks passed")
