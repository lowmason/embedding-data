'''Stage 13 offline checks at raw setup and transport boundaries.'''

import socket
from collections import Counter
from functools import partial

import httpx
import pytest
import worker_profile_fixtures
from acs_target_fixtures import install_counted_guards

from embedding_data import cps_flow_references, ita_index_references, paths

@pytest.mark.parametrize(('attempt', 'category'), [
    (lambda: socket.create_connection(('127.0.0.1', 0)), 'network'),
    (lambda: (paths.PROJECT_ROOT / '.env').open(), 'environment_file'),
    (lambda: (paths.DATA_DIR / 'raw/manifest.jsonl').open(), 'live_client'),
    (lambda: httpx.Client(), 'network'),
    (lambda: httpx.Client(transport=httpx.BaseTransport()), 'network'),
    (lambda: httpx.Client(transport=httpx.MockTransport(None),
                          proxy='http://localhost'), 'network'),
    (lambda: httpx.Client(transport=httpx.MockTransport(None),
                          mounts={'http://': httpx.BaseTransport()}), 'network'),
    (lambda: cps_flow_references.make_client(), 'live_client'),
    (lambda: cps_flow_references.make_client(httpx.BaseTransport()), 'live_client'),
])
def test_counted_denial_with_mock_opt_in(monkeypatch, attempt, category):
    counts = Counter()
    install_counted_guards(monkeypatch, counts, allow_mock_transport=True)
    with pytest.raises(AssertionError, match='protected access'):
        attempt()
    assert counts == {category: 1}


def test_explicit_mock_reaches_only_fixture(monkeypatch):
    counts = Counter()
    requests = []

    def serve(request):
        requests.append(str(request.url))
        return httpx.Response(200)

    install_counted_guards(monkeypatch, counts, allow_mock_transport=True)
    with cps_flow_references.make_client(httpx.MockTransport(serve)) as client:
        assert client.get('https://fixture.invalid/reference').status_code == 200
    assert requests == ['https://fixture.invalid/reference']
    assert not counts


def test_stage12_raw_setup_counts_caught_attempt(tmp_path, monkeypatch):
    counts = Counter()

    class EndProbe(Exception):
        pass

    def probe(*args, **kwargs):
        with pytest.raises(AssertionError, match='protected access'):
            httpx.Client(transport=httpx.BaseTransport())
        raise EndProbe

    monkeypatch.setattr(worker_profile_fixtures, 'acquire_fixture', probe)
    with pytest.raises(EndProbe):
        worker_profile_fixtures.seed_stage12_chain(
            tmp_path, monkeypatch, guard=partial(install_counted_guards, counts=counts))
    assert counts == {'network': 1}


def test_stage12_upstream_guards_keep_counting(tmp_path, monkeypatch):
    from pathlib import Path

    from embedding_data import acs_mapping_bundle

    counts = Counter()
    checkpoints = []
    read_text = Path.read_text

    def probe(checkpoint):
        before = counts.copy()
        with pytest.raises(AssertionError):
            socket.create_connection(('127.0.0.1', 0))
        assert counts == before + Counter(network=1)
        checkpoints.append(checkpoint)

    def read_setup_file(path, *args, **kwargs):
        if path.parts[-2:] == ('ct', 'provenance.json'):
            probe('ct_files')
        if path.name == 'reference-layouts.json':
            probe('mapping_references')
        return read_text(path, *args, **kwargs)

    class EndProbe(Exception):
        pass

    def probe_build(*args, **kwargs):
        probe('mapping_build')
        raise EndProbe

    monkeypatch.setattr(Path, 'read_text', read_setup_file)
    monkeypatch.setattr(acs_mapping_bundle, 'build', probe_build)
    with pytest.raises(EndProbe):
        worker_profile_fixtures.seed_stage12_chain(
            tmp_path, monkeypatch, guard=partial(install_counted_guards, counts=counts))
    assert checkpoints == ['ct_files', 'mapping_references', 'mapping_build']


@pytest.mark.parametrize('chain', ['area_mix', 'establishment'])
def test_ita_raw_seed_counts_caught_attempts(tmp_path, monkeypatch, chain):
    import ita_establishment_fixtures
    import target_fixtures

    counts = Counter()

    class EndProbe(Exception):
        pass

    def seed_probe(*args, **kwargs):
        for category, attempt in (
            ('network', lambda: socket.create_connection(('127.0.0.1', 0))),
            ('environment_file', lambda: (paths.PROJECT_ROOT / '.env').open()),
            ('live_client', ita_index_references.make_client),
        ):
            before = counts.copy()
            with pytest.raises(AssertionError):
                attempt()
            assert counts == before + Counter({category: 1})
        raise EndProbe

    if chain == 'area_mix':
        monkeypatch.setattr(target_fixtures, 'seed_inputs', seed_probe)
        run = target_fixtures.run_ita_v12
    else:
        monkeypatch.setattr(ita_establishment_fixtures, 'seed_establishment_inputs', seed_probe)
        run = ita_establishment_fixtures.run_establishment_v12
    with pytest.raises(EndProbe):
        run(tmp_path, monkeypatch, counts=counts)


@pytest.mark.parametrize('survey', ['acs', 'cps'])
def test_standalone_survey_counts_during_reference_setup(tmp_path, monkeypatch, survey):
    from pathlib import Path

    import acs_mapping_fixtures
    import cps_flow_fixtures
    from acs_target_fixtures import run_acs_target_v12

    read_text = Path.read_text

    class EndProbe(Exception):
        pass

    def check_reference_layout(path, *args, **kwargs):
        if path.name == 'reference-layouts.json':
            with pytest.raises(AssertionError, match='protected access'):
                socket.create_connection(('127.0.0.1', 0))
            raise EndProbe
        return read_text(path, *args, **kwargs)

    def seed_reference(directory, patch, **kwargs):
        acs_mapping_fixtures.seed_mapping_references(directory, patch)

    monkeypatch.setattr(Path, 'read_text', check_reference_layout)
    if survey == 'acs':
        monkeypatch.setattr(acs_mapping_fixtures, 'seed_reconciliation_inputs', seed_reference)
        run = run_acs_target_v12
    else:
        monkeypatch.setattr(cps_flow_fixtures, 'seed_cps_chain', seed_reference)
        run = cps_flow_fixtures.run_cps_flow_v12
    with pytest.raises(EndProbe):
        run(tmp_path / 'data', monkeypatch)


def test_standalone_acs_counts_population_guards(tmp_path, monkeypatch):
    from pathlib import Path

    import acs_mapping_fixtures
    from acs_target_fixtures import run_acs_target_v12

    from embedding_data import ipums_census_access

    read_text = Path.read_text

    class EndProbe(Exception):
        pass

    def check_population(path, *args, **kwargs):
        if path.name == 'ct-inventory.json':
            for attempt in (ipums_census_access.read_credential,
                            httpx.HTTPTransport.handle_request,
                            httpx.AsyncHTTPTransport.handle_async_request):
                with pytest.raises(AssertionError, match='protected access'):
                    attempt(None, None)
            raise EndProbe
        return read_text(path, *args, **kwargs)

    def seed_population(directory, patch, **kwargs):
        acs_mapping_fixtures.population_case.__wrapped__(directory, patch)

    monkeypatch.setattr(Path, 'read_text', check_population)
    monkeypatch.setattr(acs_mapping_fixtures, 'seed_reconciliation_inputs', seed_population)
    with pytest.raises(EndProbe):
        run_acs_target_v12(tmp_path / 'data', monkeypatch)
